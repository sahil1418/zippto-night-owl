"""Loads the real app and each page, moves the controls, and fails on any exception."""
import pytest
from conftest import ROOT
from streamlit.testing.v1 import AppTest


def app():
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    assert not a.exception, a.exception
    return a


def page(name, setup=""):
    src = f"import sys\nsys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'src')!r}]\nimport streamlit as st\nfrom dashboard.data import Selection\nst.session_state['selection'] = Selection({setup})\nfrom dashboard.views import {name}\n{name}.page()"
    return AppTest.from_string(src, default_timeout=90).run()


def text(a):
    return " ".join(str(m.value) for m in a.markdown)


def test_overview_cards():
    t = text(app())
    for v in ["29,343", "₹1.39 crore", "₹475.08", "−₹21.52", "85.7%", "80.3%", "−₹6.32 lakh"]:
        assert v in t, v


def test_sidebar_filters_change_the_cards():
    a = app()
    a.multiselect(key="f_city").set_value(["Hyderabad"]).run()
    assert not a.exception and "−₹52.14" in text(a)
    a.radio(key="f_arm").set_value("Paid ₹25").run()
    a.selectbox(key="f_band").set_value("Day 04-24").run()
    a.select_slider(key="f_weeks").set_value((2, 5)).run()
    assert not a.exception and "Hyderabad · Day 04-24 · weeks 2 to 5 · Paid ₹25" in text(a)
    a.selectbox(key="f_store").set_value("SHYD02").run()
    assert not a.exception and "SHYD02" in text(a)
    a.multiselect(key="f_city").set_value(["Mumbai"]).run()                    # the store no longer fits the city
    assert not a.exception and a.selectbox(key="f_store").value == "All stores"
    next(b for b in a.button if b.label == "Reset filters").click().run()
    assert not a.exception and "29,343" in text(a)


def test_day_only_store_at_night_explains_itself():
    from dashboard.data import table
    day_only = sorted(set(table("cube").store_id) - set(table("econ_stores").store_id))[0]
    a = app()
    a.selectbox(key="f_store").set_value(day_only).run()
    assert not a.exception and any("No delivered orders" in i.value for i in a.info)


@pytest.mark.parametrize("name", ["overview", "economics", "experiment", "customers", "outlook", "ask", "method"])
@pytest.mark.parametrize("setup", ["", "cities=('Mumbai',), band='All hours', weeks=(3, 3), arms=('control',)", "store='SBEN01', band='Late 20-24'"])
def test_pages_render(name, setup):
    a = page(name, setup)
    assert not a.exception, a.exception


def test_simulator_moves():
    a = page("outlook")
    assert "₹87,868" in text(a)
    a.slider(key="s_fee").set_value(40).run()
    assert not a.exception and any("₹0 and ₹25 only" in w.value for w in a.warning)
    for c in ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad"):
        a.number_input(key=f"s_{c}").set_value(0)
    a.run()
    assert not a.exception
    next(b for b in a.button if b.label == "Reset simulator").click().run()
    assert not a.exception and "₹87,868" in text(a)


def test_chat():
    a = page("ask")
    a.chat_input[0].set_value("Which city loses the most money at night?").run()
    assert not a.exception and "Gurugram" in text(a)
    a.chat_input[0].set_value("DROP TABLE orders").run()
    assert not a.exception and "do not run SQL" in text(a)


def test_drill_down_every_dimension():
    a = page("economics")
    measure, by = [s for s in a.selectbox if s.label in ("Measure", "Break down by")]
    for option in by.options:
        next(s for s in a.selectbox if s.label == "Break down by").set_value(option).run()
        assert not a.exception, option
    for option in measure.options:
        next(s for s in a.selectbox if s.label == "Measure").set_value(option).run()
        assert not a.exception, option
