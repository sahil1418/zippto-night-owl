"""Look and layout helpers shared by every page."""
import html

import streamlit as st

from .data import Selection
from nightowl.formatting import count, inr, num, pct

INK, MUTED, RULE = "#17212B", "#5A6876", "#D9DFE6"
PAID, FREE = "#2A6CC4", "#D9601F"          # the two experiment groups, everywhere
GAIN, LOSS, NEUTRAL = "#2A6CC4", "#C23B3B", "#8793A0"

CSS = """
<style>
.block-container {padding-top: 4.2rem; padding-bottom: 3rem; max-width: 1240px;}
h1 {font-size: 1.9rem !important; line-height: 1.2 !important; letter-spacing: -.01em; padding-bottom: .1rem !important;}
h2 {font-size: 1.28rem !important; padding-top: 1.1rem !important;}
h3 {font-size: 1.04rem !important; padding-bottom: .1rem !important;}
.lede {color: #3B4856; font-size: 1.04rem; line-height: 1.5; max-width: 92ch; margin: .35rem 0 .9rem;}
.scope {color: #5A6876; font-size: .86rem; margin: .1rem 0 .5rem;}
.kpis {display: grid; grid-template-columns: repeat(var(--n), 1fr); gap: 0; border: 1px solid #D9DFE6; border-radius: 6px; margin: .3rem 0 1rem; overflow: hidden;}
.kpi {padding: .75rem .85rem .7rem; box-shadow: 0 0 0 .5px #D9DFE6;}
.kpi .l {color: #5A6876; font-size: .84rem;}
.kpi .v {font-size: 1.42rem; font-weight: 600; color: #17212B; line-height: 1.3; white-space: nowrap; font-variant-numeric: tabular-nums;}
.kpi .v.neg {color: #B32F2F;}
.kpi .n {color: #5A6876; font-size: .8rem; line-height: 1.35;}
.decision {border: 1px solid #D9DFE6; border-radius: 6px; background: #F3F5F8; padding: 1rem 1.2rem; margin: .2rem 0 1rem;}
.decision p {margin: 0 0 .5rem; max-width: 92ch; line-height: 1.5;}
.decision ol {margin: 0; padding-left: 1.2rem; line-height: 1.55; max-width: 92ch;}
.decision .t {font-weight: 600; font-size: 1.12rem;}
.note {color: #5A6876; font-size: .87rem; line-height: 1.45; max-width: 90ch;}
.fixed {background: #F3F5F8; border: 1px solid #D9DFE6; border-radius: 6px; padding: .5rem .8rem; font-size: .88rem; color: #3B4856; margin-bottom: .8rem;}
@media (max-width: 1240px) {.kpis {grid-template-columns: repeat(var(--m), 1fr);}}
@media (max-width: 640px) {
  .block-container {padding-left: 1rem; padding-right: 1rem;}
  .kpis {grid-template-columns: 1fr 1fr;}
  .kpi .v {font-size: 1.22rem;}
  h1 {font-size: 1.5rem !important;}
}
</style>
"""


def nowrap(text):
    """Keep a sign on the same line as its rupee amount."""
    return text.replace("−₹", "−\u2060₹").replace("+₹", "+\u2060₹")


def header(title, lede):
    st.title(title)
    st.markdown(f'<p class="lede">{lede}</p>', unsafe_allow_html=True)


def kpis(items):
    """items: (label, value, note). Built in HTML because st.metric truncates six across on a laptop."""
    cells = "".join(
        f'<div class="kpi"><div class="l">{html.escape(label)}</div><div class="v{" neg" if str(v).startswith("−") else ""}">{html.escape(str(v))}</div>'
        f'<div class="n">{html.escape(note)}</div></div>' for label, v, note in items)
    st.markdown(f'<div class="kpis" style="--n:{len(items)};--m:{3 if len(items) % 3 == 0 else 2}">{cells}</div>', unsafe_allow_html=True)


def chart(fig, key=None):
    st.plotly_chart(fig, width="stretch", theme=None, key=key, config={"displayModeBar": False, "responsive": True})


def note(text):
    st.markdown(f'<p class="note">{text}</p>', unsafe_allow_html=True)


def scope(sel):
    st.markdown(f'<p class="scope">Showing: {html.escape(sel.label())}</p>', unsafe_allow_html=True)


def fixed_population(text="This page always uses all 42,000 assigned customers over eight weeks. The sidebar filters do not apply, because filtering would break the random comparison."):
    st.markdown(f'<div class="fixed">{text}</div>', unsafe_allow_html=True)


def selection() -> Selection:
    return st.session_state["selection"]


FORMATS = {
    "₹0": lambda v: inr(v, 0), "₹2": inr, "%0": lambda v: pct(v, 0), "%1": lambda v: pct(v, 1), "%2": pct, "0": count, "1": lambda v: num(v, 1), "3": lambda v: num(v, 3),
    "auto": lambda v: count(v) if abs(v) >= 1000 or float(v).is_integer() else num(v, 3),
}


def frame(df, height="auto", **fmt):
    """Table whose numbers keep sorting as numbers but display in the house format."""
    style = df.style.format({c: (lambda v, f=FORMATS[f]: "" if v != v or v is None else f(v)) for c, f in fmt.items()})
    st.dataframe(style, hide_index=True, width="stretch", height=height)
