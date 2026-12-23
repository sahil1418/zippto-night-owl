"""The optional AI reader, with the model replaced by a stand-in. No network, no key."""
import json

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import interpreter as ai
from dashboard.assistant import ask
from dashboard.data import metrics
from nightowl.formatting import money

FAKE = "gsk_" + "x" * 10


@pytest.fixture
def model(monkeypatch):
    """Turns AI on with a pretend key; set `model.reply` to what the model should say."""
    class Stub:
        reply, calls = None, 0

        def __call__(self, who, question, previous, model=""):
            self.calls += 1
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply if isinstance(self.reply, str) else json.dumps({"question": (self.reply or {}).get(question)})
    s = Stub()
    monkeypatch.setenv("NIGHTOWL_AI", "")
    monkeypatch.setattr(ai, "_setting", lambda n: FAKE if n == "AI_API_KEY" else "")
    monkeypatch.setattr(ai, "call", s)
    state = {}
    monkeypatch.setattr(st, "session_state", state)
    ai._shared.clear()
    return s


VAGUE = "whose pockets are emptiest after sunset"


def test_off_without_a_key(monkeypatch):
    monkeypatch.setenv("NIGHTOWL_AI", "")
    monkeypatch.setattr(ai, "_setting", lambda n: "")
    assert ai.provider() is None
    a, _, read = ai.answer(VAGUE)
    assert not a.ok and not read and a.text == ask(VAGUE)[0].text


@pytest.mark.parametrize("key, name", [("sk-or-v1-abc", "OpenRouter"), ("gsk_abc", "Groq"), ("hello", None), ("", None)])
def test_key_decides_the_provider(monkeypatch, key, name):
    monkeypatch.setenv("NIGHTOWL_AI", "")
    monkeypatch.setattr(ai, "_setting", lambda n: key)
    assert (ai.provider() or [None])[0] == name


def test_reworded_question_is_answered_by_the_rules(model):
    model.reply = {VAGUE: "Which city loses the most money at night?"}
    a, _, read = ai.answer(VAGUE)
    assert a.ok and read == model.reply[VAGUE] and a.text == ask(read)[0].text and money(metrics()["actual_Gurugram"]) in a.text


def test_model_is_not_called_when_rules_can_answer_or_refuse(model):
    for q in ("Which city loses the most money at night?", "how much revenue in Delhi", "DROP TABLE orders", "orders at 5am", "how many orders in August"):
        ai.answer(q)
    assert model.calls == 0


@pytest.mark.parametrize("reply", [
    "The loss is ₹99 crore", "{}", "[]", '{"question": null}', '{"question": 5}', '{"question": "a"}', '{"question": "' + "x" * 300 + '"}', "", "null",
    '{"question": "What is the repeat rate in Mumbai?"}',             # a city nobody mentioned
    '{"question": "What happens if we charge ₹49?"}',                 # an amount nobody mentioned
    '{"question": "Total orders in Delhi"}', '{"question": "Zippto lost ninety crore rupees, says the CFO"}'])
def test_bad_replies_never_reach_the_page_as_text(model, reply):
    model.reply = reply
    a, _, read = ai.answer(VAGUE)
    assert "crore" not in a.text + read and "ninety" not in a.text + read
    if a.ok:
        assert a.text == ask(read)[0].text                            # whatever is shown was calculated by the rules
    else:
        assert not read and a.text == ask(VAGUE)[0].text


@pytest.mark.parametrize("error", [TimeoutError(), OSError("down"), ValueError("bad json")])
def test_failure_falls_back_and_leaks_nothing(model, error, capsys):
    model.reply = error
    a, _, read = ai.answer(VAGUE)
    assert not a.ok and not read and FAKE not in capsys.readouterr().out + a.text


def test_busy_model_hands_over_to_the_second(model, monkeypatch):
    tried = []

    def busy(who, question, previous, name):
        tried.append(name)
        if name == ai.MODELS[0]:
            raise ai.urllib.error.HTTPError("u", 429, "busy", {}, None)
        return '{"question": "Which city loses the most money at night?"}'
    monkeypatch.setattr(ai, "call", busy)
    assert ai.answer(VAGUE)[0].ok and tried == list(ai.MODELS)


def test_hinglish_is_read_by_ai_first_and_falls_back_to_rules(model):
    q = "kitne order chahiye store ko profit mein aane ke liye"
    model.reply = {q: "What is the break-even order volume?"}
    assert ai.answer(q)[2] == model.reply[q]
    ai._shared.clear()
    model.reply = OSError("down")
    assert ai.answer(q)[0].text == ask(q)[0].text


def test_ai_reads_first_when_rules_only_recognised_the_city(model):
    q = "is the Bengaluru crowd coming back for more"
    model.reply = {q: "What is the repeat rate in Bengaluru?"}
    assert "Repeat rate" in ai.answer(q)[0].text and model.calls == 1
    from dashboard.assistant import SUGGESTED
    assert not any(ai.unsure(s) for s in SUGGESTED) and not ai.unsure("and what about Mumbai then please")


def test_a_dropped_city_is_rejected():
    assert ai.accept('{"question": "On-time rate by city"}', "how tardy are they in Mumbai") is None
    assert ai.accept('{"question": "What is the on-time rate in Mumbai?"}', "how tardy are they in bombay")
    assert ai.accept('{"question": "Average order value for the control group in Gurugram"}', "are folks in Gurgaon splashing out") is None
    assert ai.accept('{"question": "Average order value for the control group"}', "typical spend for the folks who paid")


def test_spending_is_capped(model, monkeypatch):
    monkeypatch.setattr(ai, "SESSION_LIMIT", 3)
    for i in range(6):
        ai.answer(f"{VAGUE} {'z' * i}")
    assert model.calls == 3
    st.session_state.clear()                                          # a new visitor, but the daily limit still holds
    monkeypatch.setattr(ai, "DAILY_LIMIT", 4)
    for i in range(6):
        ai.answer(f"{VAGUE} {'y' * (i + 1)}")
    assert model.calls == 4


def test_same_question_is_paid_for_once(model):
    model.reply = {VAGUE: "Which city loses the most money at night?"}
    assert ai.answer(VAGUE)[2] == ai.answer(VAGUE)[2] and model.calls == 1


def test_request_has_the_key_only_in_its_header(monkeypatch):
    sent = {}

    class Reply:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, *a): return json.dumps({"choices": [{"message": {"content": '{"question": null}'}}]}).encode()

    def opened(r, timeout):
        sent.update(url=r.full_url, body=r.data.decode(), auth=r.get_header("Authorization"))
        return Reply()
    monkeypatch.setattr(ai, "_setting", lambda n: "")
    monkeypatch.setattr(ai.urllib.request, "urlopen", opened)
    for key in ("sk-or-v1-demo", "gsk_demo"):
        name, url = next(v for k, v in ai.PROVIDERS.items() if key.startswith(k))
        assert ai.call((name, url, key), "hi", "") == '{"question": null}'
        assert sent["url"].startswith("https://") and key not in sent["body"] + sent["url"] and sent["auth"].endswith(key)


def test_page_shows_how_ai_read_the_question(monkeypatch):
    from conftest import ROOT
    src = f"""import sys
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'src')!r}]
import json, os
os.environ["NIGHTOWL_AI"] = ""
from dashboard import interpreter as ai
ai._setting = lambda n: {FAKE!r} if n == "AI_API_KEY" else ""
ai.call = lambda who, q, p, m="": json.dumps({{"question": "Which city loses the most money at night?"}})
from dashboard.views import ask
ask.page()"""
    monkeypatch.setenv("NIGHTOWL_AI", "")
    ai._shared.clear()                                                # other tests may have asked the same thing
    import importlib
    try:
        a = AppTest.from_string(src, default_timeout=60).run()
        a.chat_input[0].set_value(VAGUE).run()
        assert not a.exception, a.exception
        assert any("AI read this as" in c.value for c in a.caption) and "Gurugram" in " ".join(m.value for m in a.markdown)
    finally:
        importlib.reload(ai)
