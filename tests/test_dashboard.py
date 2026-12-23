"""Every sidebar combination against the raw rows, plus the simulator's own arithmetic."""
from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from dashboard.data import CITIES, Selection, metrics, summarise, table
from nightowl.config import BANDS
from nightowl.scenarios import simulate

ARMS = ["control", "free_delivery"]
SUBSETS = [()] + [c for k in (1, 2, 3) for c in combinations(CITIES, k)]            # all four together equals none
RANGES = [(a, b) for a in range(1, 9) for b in range(a, 9)]


@pytest.fixture(scope="module")
def truth(tables):
    """Delivered post-launch orders straight from the raw file, in pandas, with store cost spread by hand."""
    o = tables["orders"]
    d = o[~o.id_copy & ~o.is_test & (o.status == "DELIVERED") & (o.ist >= "2026-09-28")].copy()
    ref = o[~o.id_copy & (o.status == "REFUNDED")]
    ref = ref.assign(order_id=ref.order_id.str.replace("-R", "", regex=False)).set_index("order_id").gmv
    d["refund"] = -d.order_id.map(ref).fillna(0)
    d["dt"] = d.ist.dt.normalize()
    d["w"] = (d.dt - pd.Timestamp("2026-09-28")).dt.days // 7
    night = d.hr_ist < 4
    rider = d.hr_ist.map(tables["cost_rider_by_hour"].set_index("hour").rider_cost_per_order)
    load = d[night].groupby(["store_id", "dt"]).order_id.transform("size")
    d["cm"] = .22 * (d.gmv - d.discount) + d.delivery_fee - rider - 7 - (2300 / load).reindex(d.index).fillna(0)
    d["ontime"] = (d.delivered_minutes <= d.promised_minutes).astype(int)
    d["arm"] = d.customer_id.map(tables["experiment_assignment"].set_index("customer_id").experiment_group)
    d["cell"] = d.store_city.map(CITIES.index) * 2 + d.arm.map(ARMS.index)
    d["cust"] = pd.factorize(d.customer_id)[0]
    return d


@pytest.mark.raw
@pytest.mark.parametrize("band", list(BANDS))
def test_every_filter_combination(truth, band):
    """15 city choices x 36 week ranges x 3 groups for each of 7 hour bands: 11,340 combinations."""
    lo, hi = BANDS[band]
    d = truth[(truth.hr_ist >= lo) & (truth.hr_ist < hi)]
    f = ["one", "gmv", "refund", "cm", "ontime"]
    cube = np.stack([np.bincount(d.cell * 8 + d.w, weights=np.ones(len(d)) if c == "one" else d[c], minlength=64).reshape(8, 8) for c in f])
    n = truth.cust.max() + 1
    per = np.bincount(d.cust * 8 + d.w, minlength=n * 8).reshape(n, 8)
    home = np.zeros(n, int)
    home[d.cust] = d.cell
    checked = 0
    for w in RANGES:
        k = per[:, w[0] - 1:w[1]].sum(axis=1)
        buyers, repeat = np.bincount(home[k > 0], minlength=8), np.bincount(home[k > 1], minlength=8)
        for cities in SUBSETS:
            for arms in ((), ("control",), ("free_delivery",)):
                cells = [CITIES.index(c) * 2 + ARMS.index(a) for c in (cities or CITIES) for a in (arms or ARMS)]
                want = cube[:, cells, w[0] - 1:w[1]].sum(axis=(1, 2))
                r = summarise(Selection(cities=cities, band=band, weeks=w, arms=arms)).iloc[0]
                got = r[["orders", "gmv", "refund", "cm", "on_time"]].to_numpy(float)
                assert np.allclose(got, want, atol=.05, rtol=1e-9), (cities, w, arms, got, want)
                assert (r.buyers, r.repeaters) == (buyers[cells].sum(), repeat[cells].sum()), (cities, w, arms)
                assert r.aov == pytest.approx(want[1] / want[0]) and r.cm_per_order == pytest.approx(want[3] / want[0], abs=1e-3)
                checked += 1
    assert checked == 15 * 36 * 3


@pytest.mark.raw
def test_every_store(truth):
    for band in BANDS:
        lo, hi = BANDS[band]
        g = truth[(truth.hr_ist >= lo) & (truth.hr_ist < hi)].groupby("store_id")
        want, reps = g.agg(orders=("order_id", "size"), cm=("cm", "sum")), g.customer_id.apply(lambda s: (s.value_counts() > 1).sum())
        got = summarise(Selection(band=band), "store_id")
        assert (got.orders == want.orders).all() and np.allclose(got.cm, want.cm, atol=.05) and (got.repeaters == reps).all()


def test_headline_cards_match_metrics():
    r, m = summarise(Selection()).iloc[0], metrics()
    for card, key in [("orders", "night_orders"), ("aov", "night_aov"), ("cm_per_order", "night_cm"), ("repeat_pct", "repeat"), ("on_time_pct", "night_on_time"), ("refund_pct", "night_refund"), ("cm", "night_total"), ("within_10_pct", "night_within_10")]:
        assert r[card] == pytest.approx(m[key], rel=1e-5), card


@pytest.mark.parametrize("by", ["city", "store_id", "week", "hr", "arm"])
def test_breakdowns_add_up(by):
    s = Selection(band="All hours")
    assert summarise(s, by)[["orders", "cm", "gmv"]].sum().to_numpy() == pytest.approx(summarise(s)[["orders", "cm", "gmv"]].iloc[0].to_numpy(float))


def test_empty_selection_does_not_divide_by_zero():
    day_only = sorted(set(table("cube").store_id) - set(table("econ_stores").store_id))[0]
    r = summarise(Selection(store=day_only)).iloc[0]
    assert not r.orders > 0 and pd.isna(r.cm_per_order) and pd.isna(r.repeat_pct)


def test_combined_risk_table_by_hand():
    """Both risks at once, recomputed from the inputs without the scenario model."""
    r, i = table("plan_risk"), table("scenario_inputs").set_index("city")
    earns, store = i.users * i.paid_orders_per_user * (i.paid_goods_margin + 25 - 58 - 7), 56 * 2300
    small = ["Gurugram", "Hyderabad"]
    rest = earns.drop(small).sum() - 8 * store
    assert len(r) == 20 and not r.duplicated(["orders_lost", "cost_stops"]).any()
    for x in r.itertuples():
        kept = earns[small].sum() * (1 - x.orders_lost)
        assert x.result == pytest.approx(rest + kept - 4 * store - 4 * store * (1 - x.cost_stops), abs=1)
        assert x.four_stores == pytest.approx(rest + earns[small].sum() - 8 * store, abs=1)
        assert x.both_closed == pytest.approx(rest - 8 * store * (1 - x.cost_stops), abs=1)
        for share, target in ((x.needed_for_profit, 0), (x.needed_to_beat_four, x.four_stores)):
            assert rest + kept - 4 * store - 4 * store * (1 - share) == pytest.approx(target, abs=1)
    at = r.set_index(["orders_lost", "cost_stops"]).result
    assert at[.1, 1.0] == pytest.approx(metrics()["plan_total"], abs=1) and at[.2, 1.0] == pytest.approx(metrics()["plan_stress"], abs=1)
    assert (r.result > r.four_stores).all() and (r.result > 0).sum() == 11                            # the claims made in words


def test_simulator_reproduces_published_scenarios():
    i, m = table("scenario_inputs"), metrics()
    assert simulate(i).result.sum() == pytest.approx(m["paid_total"], abs=1)
    plan = simulate(i, stores={"Gurugram": 2, "Hyderabad": 2}, leakage={"Gurugram": .1, "Hyderabad": .1})
    assert plan.result.sum() == pytest.approx(m["plan_total"], abs=1)
    kept = simulate(i, stores={"Gurugram": 2, "Hyderabad": 2}, leakage={"Gurugram": .1, "Hyderabad": .1}, avoidable=m["plan_avoidable_needed"] / 100)
    assert kept.result.sum() == pytest.approx(0, abs=5)                                               # the stated break-even share


def test_simulator_edges():
    i = table("scenario_inputs")
    shut = simulate(i, stores={c: 0 for c in CITIES}, leakage={c: 1 for c in CITIES})
    assert shut.result.sum() == 0 and shut.orders.sum() == 0
    assert simulate(i, stores={c: 0 for c in CITIES}, leakage={c: 1 for c in CITIES}, avoidable=0).result.sum() == pytest.approx(-896 * 2300)
    assert simulate(i, fee=0).orders.sum() > simulate(i, fee=25).orders.sum() > simulate(i, fee=50).orders.sum()
    assert simulate(i, fee=25, demand=0).result.sum() == pytest.approx(simulate(i, fee=25, nights=28).result.sum() * 2)
