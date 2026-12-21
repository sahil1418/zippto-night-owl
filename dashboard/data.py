"""Reads the published aggregates and answers every filtered question from them.

Ratios are always rebuilt from sums. Store cost is carried on each order row exactly as the
pipeline allocated it, so filtering never re-spreads it.
"""
import json
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nightowl.config import BANDS, CITIES, OUT  # noqa: E402

WEEK_START = {i + 1: d for i, d in enumerate(pd.date_range("2026-09-28", periods=8, freq="7D"))}
WEEK_LABEL = {i: f"W{i} · {d:%d %b}" for i, d in WEEK_START.items()}
ARM_LABEL = {"control": "Paid ₹25", "free_delivery": "Free delivery"}


@lru_cache(maxsize=None)
def table(name):
    gz = OUT / f"{name}.csv.gz"
    return pd.read_csv(gz if gz.exists() else OUT / f"{name}.csv", dtype={"value": str} if gz.exists() else None)


@lru_cache(maxsize=1)
def metrics():
    return json.loads((OUT / "metrics.json").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Selection:
    cities: tuple = ()                 # empty means all
    band: str = "Night 00-04"
    weeks: tuple = (1, 8)              # inclusive
    arms: tuple = ()                   # empty means both
    store: str = ""
    hours: tuple = ()                  # overrides band when set

    def but(self, **kw):
        return replace(self, **kw)

    def label(self):
        hours = f"{self.hours[0]:02d}:00 to {self.hours[-1]:02d}:59" if self.hours else self.band
        a, b = self.weeks
        weeks = "all 8 weeks" if (a, b) == (1, 8) else f"week {a}" if a == b else f"weeks {a} to {b}"
        return " · ".join([self.store or ", ".join(self.cities) or "All cities", hours, weeks,
                           ", ".join(ARM_LABEL[x] for x in self.arms) or "both groups"])


def rows(s):
    c = table("cube")
    lo, hi = BANDS[s.band]
    m = c.week.between(*s.weeks) & (c.hr.isin(s.hours) if s.hours else (c.hr >= lo) & (c.hr < hi))
    if s.cities:
        m &= c.city.isin(s.cities)
    if s.arms:
        m &= c.arm.isin(s.arms)
    if s.store:
        m &= c.store_id == s.store
    return c[m]


def _buyers(s, by=None):
    """Distinct buyers and repeat buyers. A customer has one city and one arm, so those add up."""
    b = table("buyers")
    if s.hours and len(s.hours) > 1:
        return None                                   # customers overlap across hours; not published
    if s.hours or by == "hr":
        if s.store:
            return None
        b = b[b.scope == "Hour"]
        if s.hours:
            b = b[b.value == f"{s.hours[0]:02d}"]
    else:
        b = b[b.scope == s.band]
        if s.store:
            b = b[b.value == s.store]
        else:
            b = b[(b.value != "All") if by == "store_id" else (b.value == "All")]
    if s.cities:
        b = b[b.city.isin(s.cities)]
    if s.arms:
        b = b[b.arm.isin(s.arms)]
    if by == "week":
        b = b[(b.w0 == b.w1) & b.w0.between(*s.weeks)]
    else:
        b = b[(b.w0 == s.weeks[0]) & (b.w1 == s.weeks[1])]
    cols = ["buyers", "repeaters"]
    if by is None:
        return b[cols].sum().to_frame().T
    key = {"week": "w0", "hr": "value", "store_id": "value"}.get(by, by)
    g = b.groupby(key)[cols].sum()
    if by == "hr":
        g.index = g.index.astype(int)
    return g.rename_axis(by)


def summarise(s, by=None):
    """KPI table for a selection; one row, or one row per value of `by`."""
    r = rows(s)
    cols = [c for c in r.columns if c not in ("city", "store_id", "week", "hr", "arm")]
    g = r.groupby(by)[cols].sum() if by else r[cols].sum().to_frame().T
    b = _buyers(s, by)
    g = g.join(b) if b is not None else g.assign(buyers=float("nan"), repeaters=float("nan"))
    o = g.orders.where(g.orders > 0)
    return g.assign(aov=g.gmv / o, cm_per_order=g.cm / o, unit_margin=g.variable_cm / o, on_time_pct=100 * g.on_time / o,
                    within_10_pct=100 * g.within_10 / o, refund_pct=100 * g.refund / g.gmv.where(g.gmv > 0), net_gmv=g.gmv - g.refund,
                    repeat_pct=100 * g.repeaters / g.buyers.where(g.buyers > 0), store_per_order=g.store_cost / o, fee_per_order=g.fee / o)


@lru_cache(maxsize=1)
def store_city():
    return table("cube").drop_duplicates("store_id").set_index("store_id").city.to_dict()
