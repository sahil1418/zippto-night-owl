import re

import streamlit as st

from .. import charts
from ..assistant import SUGGESTED, Context
from ..interpreter import answer, provider
from ..ui import chart, frame, header, note, nowrap


def kind(name, col):
    """Display format for an answer's column, from its heading."""
    low = name.lower()
    if low in ("95% low", "95% high"):
        return "0"
    if "%" in name or "rate" in low or "within" in low:
        return "%1"
    if "per store-night" in low or "per night" in low or low.startswith("break-even orders"):
        return "1"
    if low in ("orders", "buyers", "rows", "removed"):
        return "0"
    if any(k in low for k in ("contribution", "cost", "gmv", "fee", "basket", "value", "result", "discount", "change")):
        return "₹0" if col.abs().max() > 5000 else "₹2"
    return "3" if col.abs().max() < 1 else "auto"


def render(a, key):
    st.markdown(nowrap(a.text))
    if a.chart is not None and a.table is not None and len(a.table) > 1:
        chart(charts.answer_chart(a.chart, a.table), key=f"c{key}")
    if a.table is not None:
        with st.expander("Data", expanded=a.chart is None and len(a.table) <= 12):
            frame(a.table, **{c: kind(c, a.table[c]) for c in a.table.select_dtypes("number").columns})
    if a.ok and (a.calc or a.source):
        with st.expander("How this was calculated"):
            st.markdown("  \n".join(x for x in [f"**Type:** {a.basis}", f"**Scope:** {a.scope}" if a.scope else "", f"**Calculation:** {a.calc}" if a.calc else "", f"**Source:** outputs/{a.source}" if a.source else ""] if x))


def page():
    header("Ask the data", "Type a question in plain English. Follow-ups such as “and in Mumbai?” keep the earlier filters.")
    ai = provider()
    note("Every number is calculated by fixed rules from published totals, never written by AI. "
         + (f"If the rules cannot read your question, an AI model rewords it through {ai[0]}, so please leave out personal details. " if ai else "")
         + "The sidebar filters do not apply here; name the city, week, hour or group in your question.")
    st.session_state.setdefault("chat", [])
    st.session_state.setdefault("chat_ctx", Context())
    asked = None
    with st.container(horizontal=True):
        for i, q in enumerate(SUGGESTED):
            if st.button(q, key=f"sug{i}"):
                asked = q
    typed = st.chat_input("For example: which store loses the most money?", max_chars=400)
    asked = typed or asked
    if asked:
        past = st.session_state["chat"]
        with st.spinner("Working it out"):
            a, st.session_state["chat_ctx"], read_as = answer(asked, st.session_state["chat_ctx"], (past[-1][2] or past[-1][0]) if past else "")
        st.session_state["chat"] = (past + [(asked, a, read_as)])[-12:]
    for i, (q, a, read_as) in enumerate(st.session_state["chat"]):
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(q.replace("$", "\\$"))
        with st.chat_message("assistant", avatar=":material/query_stats:"):
            if read_as:
                st.caption("AI read this as: " + re.sub(r"([\\`*_\[\]<>$#|~:])", r"\\\1", read_as))
            render(a, i)
    if st.session_state["chat"]:
        def clear():
            st.session_state.update(chat=[], chat_ctx=Context())
        st.button("Clear conversation", on_click=clear)
