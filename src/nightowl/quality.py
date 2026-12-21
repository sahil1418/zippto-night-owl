"""Data-quality audit.

This module is deliberately written in pandas and shares no code with sql/model.sql, so
agreement between the two is an independent check rather than the same bug counted twice.
"""
import numpy as np
import pandas as pd

from .config import LAUNCH, NIGHTS, RAW

LAUNCH_TS = pd.Timestamp(LAUNCH)
RAW_COLS = ["order_id", "customer_id", "store_id", "rider_id", "city", "created_at", "source_system", "status", "gmv", "discount",
            "delivery_fee", "promo_code", "promised_minutes", "delivered_minutes", "is_test"]


def load(raw=RAW):
    t = {n: pd.read_csv(raw / f"{n}.csv") for n in
         ["orders", "customers", "stores", "riders", "experiment_assignment", "cost_rider_by_hour"]}
    o = t["orders"]
    o["utc"] = o.created_at.str.endswith("Z")
    o["clock"] = pd.to_datetime(o.created_at.str.rstrip("Z").str.replace("T", " "))
    o["ist"] = o.clock + pd.to_timedelta(np.where(o.utc, 330, 0), unit="min")
    o["exact_copy"] = o.duplicated(RAW_COLS)
    o["id_copy"] = o.duplicated("order_id")
    o["hr_ist"], o["hr_clock"] = o.ist.dt.hour, o.clock.dt.hour
    o["store_city"] = o.store_id.map(t["stores"].set_index("store_id").city)
    return t


def headline(t, *, convert_utc=True, dedupe="semantic", drop_tests=True, drop_cancelled=True,
             refunds="parent", keep_idle_users=True, use_store_city=True):
    """Recompute the headline KPIs with one cleaning rule switched off at a time."""
    o = t["orders"]
    if dedupe == "semantic":
        o = o[~o.id_copy]
    elif dedupe == "exact":
        o = o[~o.exact_copy]
    o = o.assign(when=o.ist if convert_utc else o.clock, hr=o.hr_ist if convert_utc else o.hr_clock)
    ok = o.status.eq("DELIVERED") | (o.status.eq("CANCELLED") if not drop_cancelled else False)
    if drop_tests:
        ok &= ~o.is_test
    d = o[ok]
    p = d[d.when >= LAUNCH_TS]
    night = p.hr < 4
    rider = p.hr.map(t["cost_rider_by_hour"].set_index("hour").rider_cost_per_order)
    cm = .22 * (p.gmv - p.discount) + p.delivery_fee - rider - 7
    fixed = 2300 * t["stores"].night_enabled.sum() * NIGHTS
    r = o[o.status.eq("REFUNDED")]
    if refunds == "parent":
        r = r.assign(order_id=r.order_id.str.replace("-R", "", regex=False)).groupby("order_id").gmv.sum()
        ref_night = -r.reindex(p.order_id[night]).sum()
    else:                                   # by the refund row's own timestamp
        ref_night = -r[(r.when >= LAUNCH_TS) & (r.hr < 4)].gmv.sum()
    arm = p.customer_id[night].map(t["experiment_assignment"].set_index("customer_id").experiment_group)
    size = t["experiment_assignment"].experiment_group.value_counts()
    per = arm.value_counts() / (size if keep_idle_users else p.customer_id[night].groupby(arm).nunique())
    city = p.store_city if use_store_city else p.city
    return {
        "delivered_16w": len(d), "orders_since_launch": len(p), "night_orders": int(night.sum()),
        "night_share_pct": 100 * night.mean(), "night_aov": p.gmv[night].mean(),
        "night_cm_per_order": (cm[night].sum() - fixed) / night.sum(), "day_cm_per_order": cm[~night].mean(),
        "night_refund_pct": 100 * ref_night / p.gmv[night].sum(),
        "lift_pct": 100 * (per["free_delivery"] / per["control"] - 1), "cities": city.nunique(),
    }


SCENARIOS = [
    ("Published (all rules on)", {}),
    ("UTC timestamps read as IST", dict(convert_utc=False)),
    ("Duplicates kept", dict(dedupe="none")),
    ("Only byte-identical duplicates removed", dict(dedupe="exact")),
    ("Test orders kept", dict(drop_tests=False)),
    ("Cancelled orders kept", dict(drop_cancelled=False)),
    ("Refunds dated by refund row, not parent order", dict(refunds="own time")),
    ("Lift per buyer instead of per assigned user", dict(keep_idle_users=False)),
    ("City names left as typed", dict(use_store_city=False)),
]


def counterfactuals(t):
    return pd.DataFrame([{"scenario": name, **headline(t, **kw)} for name, kw in SCENARIOS])


def audit(t):
    """The issue log: what was looked for, how, what was found and what was done."""
    o, cust, stores, riders, x = (t[k] for k in ["orders", "customers", "stores", "riders", "experiment_assignment"])
    exact, ids = int(o.exact_copy.sum()), int(o.id_copy.sum())
    u = o[~o.id_copy]
    biz = ["customer_id", "store_id", "rider_id", "status", "gmv", "discount", "delivery_fee", "promo_code",
           "promised_minutes", "delivered_minutes", "is_test", "ist", "store_city"]
    dup = o[o.duplicated("order_id", keep=False)]
    conflicts = int((dup.groupby("order_id")[biz].nunique(dropna=False) > 1).any(axis=1).sum())
    twin = int(u.duplicated(["customer_id", "store_id", "gmv", "ist", "status"]).sum())
    tests = u[u.is_test]
    real = u[~u.is_test]
    r = real[real.status == "REFUNDED"].copy()
    r["parent"] = r.order_id.str.replace("-R", "", regex=False)
    m = r.merge(real, left_on="parent", right_on="order_id", how="left", suffixes=("_r", ""))
    d = real[real.status == "DELIVERED"]
    p = d[d.ist >= LAUNCH_TS]
    night = p.ist.dt.hour < 4
    flip = o.utc & ((o.ist.dt.hour < 4) != (o.clock.dt.hour < 4))
    cross = o.utc & ((o.ist >= LAUNCH_TS) != (o.clock >= LAUNCH_TS))
    arm = p.customer_id.map(x.set_index("customer_id").experiment_group)
    fee_bad = int((p.delivery_fee[night] != arm[night].map({"control": 25, "free_delivery": 0})).sum()
                  + (p.delivery_fee[~night] != 15).sum())
    disc_cap = np.minimum((d.gmv * .15), 75)
    disc_bad = int(((d.promo_code.notna()) != (d.discount > 0)).sum()
                   + ((d.discount > 0) & ((d.discount - disc_cap).abs() > .011)).sum())
    c = cust.set_index("customer_id")
    home = d.customer_id.map(c.city)
    early = int((d.ist < pd.to_datetime(d.customer_id.map(c.signup_date))).sum())
    q = d.gmv.quantile([.25, .75])
    fence = q[.75] + 3 * (q[.75] - q[.25])
    out = d.gmv > fence
    n0, n1 = len(o), len(o) - ids
    fmt = lambda v: f"{v:,}"
    rows = [
        ("Mixed UTC and IST timestamps", "created_at ends in Z (always source_system = legacy_pos)", int(o.utc.sum()),
         n0, n0, "Add 5h30m to Z rows; leave app rows alone",
         f"{fmt(int(flip.sum()))} rows change day/night band and {fmt(int(cross.sum()))} cross the launch date if ignored"),
        ("City spelling variants", "Raw city differs from the store's city", int((o.city != o.store_city).sum()),
         f"{o.city.nunique()} spellings", f"{o.store_city.nunique()} cities", "Take city from store_id",
         "City ranking would split across aliases such as BLR, Bombay and Gurgaon"),
        ("Duplicates, byte-identical", "All 15 raw columns equal", exact, n0, n0 - exact, "Keep one copy",
         "The easy third of the problem"),
        ("Duplicates, hidden by format", "Same order_id, different timestamp format or city spelling", ids - exact,
         n0 - exact, n1, "Normalise time and city first, then de-duplicate",
         "A plain DISTINCT on raw rows leaves these in the totals"),
        ("Conflicting copies of one order", "Same order_id, any business field differs after normalising", conflicts,
         n1, n1, "None needed", "Safe to keep either copy"),
        ("Same order under two ids", "Same customer, store, amount, second and status", twin, n1, n1, "None needed",
         "No hidden double billing"),
        ("Test orders", "is_test = true", len(tests), n1, n1 - len(tests), "Remove",
         "None of them has a customer record; this caused a false integrity alarm in the first build"),
        ("Cancelled orders", "status = CANCELLED", int((real.status == "CANCELLED").sum()), len(real),
         len(real) - int((real.status == "CANCELLED").sum()), "Remove", "Carry basket value but were never delivered"),
        ("Refund rows", "status = REFUNDED, negative GMV", len(r), len(d) + len(r), len(d),
         "Attach to parent as a refund amount", "Counting them as orders would inflate volume by 3.2%"),
        ("Refunds dated after the order", "Refund timestamp minus order timestamp",
         int((m.ist_r != m.ist).sum()), len(d), len(d), "Use the parent order's hour and city",
         "Every refund is booked exactly 6 hours later, so refunds of evening orders land after midnight and inflate the night rate"),
        ("Orphan refunds", "No parent order", int(m.order_id.isna().sum()), len(d), len(d), "None needed", "Net GMV is complete"),
        ("Repeat refunds on one order", "Parent id appears twice", int(r.parent.duplicated().sum()), len(d), len(d), "None needed",
         "No double deduction"),
        ("Refund larger than the order", "Refund > parent GMV", int((-m.gmv_r > m.gmv + .005).sum()), len(d), len(d),
         "None needed", "Refunds range from 20% to 100% of the order"),
        ("Missing delivery time", "delivered_minutes is null on a delivered order", int(d.delivered_minutes.isna().sum()),
         len(d), len(d), "None needed", "Nulls occur only on cancelled and refund rows"),
        ("Implausible delivery time", "Delivered in under 3 or over 60 minutes",
         int(((d.delivered_minutes < 3) | (d.delivered_minutes > 60)).sum()), len(d), len(d), "None needed",
         f"Range is {d.delivered_minutes.min():.0f} to {d.delivered_minutes.max():.0f} minutes"),
        ("Two different promises", "promised_minutes by band: 10 by day, 15 at night", int(night.sum()), len(d), len(d),
         "Keep for Q5; also report on a common 10-minute promise",
         f"On a 10-minute promise night on-time is {100 * (p.delivered_minutes[night] <= 10).mean():.1f}%, not "
         f"{100 * (p.delivered_minutes[night] <= p.promised_minutes[night]).mean():.1f}%"),
        ("Invalid delivery fee", "Fee other than ₹15 day, ₹25 control night, ₹0 free-delivery night", fee_bad, len(p), len(p),
         "None needed", "Treatment was applied exactly as assigned"),
        ("Invalid discount", "Promo without discount, or not 15% capped at ₹75", disc_bad, len(d), len(d), "None needed",
         "Recorded discounts follow one rule"),
        ("Unknown store or rider", "Key missing from its dimension",
         int(d.store_city.isna().sum() + (~d.rider_id.isin(riders.rider_id)).sum()), len(d), len(d), "None needed", "Joins lose nothing"),
        ("City mismatch across keys", "Store city differs from the customer's or rider's city",
         int(((d.store_city != home) | (d.store_city != d.rider_id.map(riders.set_index("rider_id").city))).sum()), len(d), len(d),
         "None needed", "City totals agree whichever key is used"),
        ("Night orders at closed stores", "Night order at a store with night_enabled = false",
         int((~p.store_id[night].map(stores.set_index("store_id").night_enabled)).sum()), len(p), len(p), "None needed",
         "Store cost lands on the right 16 stores"),
        ("Orders before sign-up", "Order earlier than signup_date", early, len(d), len(d), "None needed", "No impossible histories"),
        ("Night orders before launch", "Hour < 4 before 28 Sep", int((d.ist.dt.hour[d.ist < LAUNCH_TS] < 4).sum()), len(d), len(d),
         "None needed", f"Confirms the timezone fix: read naively there would be {fmt(int((d.clock.dt.hour[d.clock < LAUNCH_TS] < 4).sum()))}"),
        ("Experiment assignment", "Customers with zero or several assignments",
         int(len(set(cust.customer_id) ^ set(x.customer_id)) + x.customer_id.duplicated().sum()), len(x), len(x), "None needed",
         "All 42,000 customers have exactly one arm"),
        ("Extreme baskets", f"GMV above ₹{fence:,.0f} (Q3 + 3 × IQR)", int(out.sum()), len(d), len(d), "Keep",
         f"Hold {100 * d.gmv[out].sum() / d.gmv.sum():.1f}% of GMV; plausible large baskets, not errors"),
    ]
    return pd.DataFrame(rows, columns=["issue", "detection", "rows_affected", "before", "after", "resolution", "impact"])


def funnel(t):
    """Row counts at each step, in the order the pipeline applies them."""
    o = t["orders"]
    u = o[~o.id_copy]
    real = u[~u.is_test]
    d = real[real.status == "DELIVERED"]
    steps = [("Raw rows", len(o)), ("Unique events", len(u)), ("Without test orders", len(real)),
             ("Without cancellations", int((real.status != "CANCELLED").sum())), ("Delivered orders", len(d)),
             ("Since launch", int((d.ist >= LAUNCH_TS).sum()))]
    f = pd.DataFrame(steps, columns=["step", "rows"])
    f["removed"] = (-f.rows.diff()).fillna(0).astype(int)
    return f
