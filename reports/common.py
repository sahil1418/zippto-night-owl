"""Shared inputs for the two PDFs. Every figure in them comes from outputs/, never from the prose."""
import base64
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nightowl.formatting import count, inr, money, num, pct  # noqa: E402,F401

M = json.loads((ROOT / "outputs" / "metrics.json").read_text(encoding="utf-8"))
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
REPO, LIVE = "https://github.com/sahil1418/zippto-night-owl", "https://zippto-night-owl-sahil1418.streamlit.app/"


def out(name):
    return pd.read_csv(ROOT / "outputs" / f"{name}.csv", encoding="utf-8")


def tab(head, rows, right=(), hi=None, widths=None):
    """HTML table; `right` lists numeric columns, `hi` the row to emphasise."""
    w = lambda i: f' style="width:{widths[i]}"' if widths else ""
    c = lambda i, v: ("r" if i in right else "") + (" neg" if re.fullmatch(r"−₹[\d,.]+( lakh| crore)?", str(v)) else "")
    h = "".join(f'<th class="{"r" if i in right else ""}"{w(i)}>{x}</th>' for i, x in enumerate(head))
    b = "".join(f'<tr{" class=hi" if n == hi else ""}>' + "".join(f'<td class="{c(i, v)}">{v}</td>' for i, v in enumerate(r)) + "</tr>" for n, r in enumerate(rows))
    return f"<table{' class=small' if len(rows) <= 8 else ''}><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


def fig(title, body, note=""):
    return f'<figure><figcaption>{title}</figcaption>{body}{f"<p class=note>{note}</p>" if note else ""}</figure>'


CUSTOMERS = count(round(M["customers_needed"], -2))        # a planning rule, so two significant figures


def ci(a, b, f):
    return f"{f(a)} to {f(b)}"


def page(title, body, cls=""):
    css = (ROOT / "reports" / "style.css").read_text(encoding="utf-8")
    font = base64.b64encode((ROOT / "assets" / "SourceSans-VF.woff2").read_bytes()).decode()
    parts = re.split(r"(<svg.*?</svg>)", body, flags=re.S)          # keep each amount on one line, outside the charts
    body = "".join(p if p.startswith("<svg") else re.sub(r"[−+]?₹[\d,.]*\d( lakh| crore)?", lambda m: f'<span class="nb">{m[0]}</span>', p) for p in parts)
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>{css.replace("FONT", "data:font/woff2;base64," + font)}</style></head><body class="{cls}">{body}</body></html>'
