"""The twelve submitted answers, from the committed files and again from the raw data."""
import json

import pandas as pd
import pytest
from conftest import ROOT

EXPECTED = {
    1: "316,981", 2: "Bengaluru ₹32,123,771.74; Mumbai ₹29,164,027.49; Gurugram ₹17,017,372.66; Hyderabad ₹16,815,852.52", 3: "16.89%", 4: "Night ₹475.08; Day ₹575.30", 5: "Night 80.31%; Day 66.58%",
    6: "Night −₹21.52; Day ₹97.17", 7: "Hyderabad −₹52.14", 8: "85.72%", 9: "Night 2.72%; Day 1.81%", 10: "3,702", 11: "102,224", 12: "Free delivery 0.746706; control 0.650129; lift 14.85%"}


def test_committed_answers():
    a = pd.read_csv(ROOT / "outputs" / "answers.csv").set_index("number")
    assert a.answer.to_dict() == EXPECTED
    text = (ROOT / "ANSWERS.md").read_text(encoding="utf-8").replace("**", "")
    for v in EXPECTED.values():
        assert v in text


def test_committed_reconciliation_passed():
    r = pd.read_csv(ROOT / "outputs" / "reconciliation.csv")
    assert len(r) >= 13 and r["pass"].all()


def test_outputs_agree_with_each_other():
    m = json.loads((ROOT / "outputs" / "metrics.json").read_text(encoding="utf-8"))
    out = lambda n: pd.read_csv(ROOT / "outputs" / f"{n}.csv")
    band = out("econ_band").set_index("band")
    assert band.orders.sum() == m["orders_post"] and band.cm["Night"] == pytest.approx(m["night_total"], abs=.01)
    assert out("econ_stores").result.sum() == pytest.approx(m["night_total"], abs=1)
    assert out("econ_city_hour").cm.sum() == pytest.approx(band.cm.sum() if len(out("econ_city_hour")) > 16 else m["night_total"], abs=1)
    assert out("fc_city").orders.sum() == pytest.approx(m["fc_total"], abs=.1)
    lad = out("scenario_ladder").set_index("option").result
    assert lad["₹25 for everyone, 16 stores"] - lad["As run: half free, 16 stores"] == pytest.approx(m["paid_gain"], abs=1)
    assert m["waiver_total"] == pytest.approx(m["waiver_cm"] * m["users_free"], abs=1)


@pytest.mark.raw
def test_sql_answers_from_raw(db):
    from nightowl import warehouse
    r = {n: d for n, _, _, d in warehouse.answers(db)}
    assert int(r[1].iloc[0, 0]) == 316981 and int(r[10].iloc[0, 0]) == 3702 and int(r[11].iloc[0, 0]) == 102224
    assert [round(float(v), 2) for v in r[2].net_gmv] == [32123771.74, 29164027.49, 17017372.66, 16815852.52]
    assert r[12].lift_pct[0] == pytest.approx(14.854998, abs=1e-5)


@pytest.mark.raw
def test_pandas_rebuild_agrees(tables):
    """Separate code, no SQL: the same answers must come out."""
    from nightowl import quality
    h = quality.headline(tables)
    assert h["delivered_16w"] == 316981 and h["night_orders"] == 29343 and h["cities"] == 4
    assert [round(h[k], 2) for k in ("night_share_pct", "night_aov", "night_cm_per_order", "day_cm_per_order", "night_refund_pct")] == [16.89, 475.08, -21.52, 97.17, 2.72]
    o = tables["orders"]
    d = o[~o.id_copy & ~o.is_test & (o.status == "DELIVERED") & (o.ist >= "2026-09-28")]
    n = d[d.hr_ist < 4]
    per = n.groupby("customer_id").size()
    assert round(100 * (per >= 2).mean(), 2) == 85.72
    assert [round(100 * (x.delivered_minutes <= x.promised_minutes).mean(), 2) for x in (n, d[d.hr_ist >= 4])] == [80.31, 66.58]


@pytest.mark.raw
def test_data_assumptions_still_hold(tables):
    o = tables["orders"]
    u = o[~o.id_copy]
    d = u[(u.status == "DELIVERED") & ~u.is_test]
    p = d[d.ist >= "2026-09-28"]
    night = p[p.hr_ist < 4].merge(tables["experiment_assignment"], on="customer_id")
    assert (d.hr_ist[d.ist < "2026-09-28"] >= 4).all()                                               # no night orders before launch
    assert set(night.delivery_fee[night.experiment_group == "control"]) == {25.0} and set(night.delivery_fee[night.experiment_group == "free_delivery"]) == {0.0}
    assert tables["experiment_assignment"].customer_id.is_unique
    enabled = tables["stores"].set_index("store_id").night_enabled
    assert enabled[p.store_id[p.hr_ist < 4].unique()].all() and enabled.sum() == 16
    ref = u[u.status == "REFUNDED"].order_id.str.replace("-R", "", regex=False)
    assert ref.is_unique and ref.isin(d.order_id).all()
    test_ids = u.customer_id[u.is_test]
    assert not test_ids.isin(tables["customers"].customer_id).any()                                   # the 900 "missing" customers


@pytest.mark.raw
def test_experiment_statistics_by_hand(tables):
    """Welch interval and conversion recomputed from raw rows with plain numpy."""
    import numpy as np
    m = json.loads((ROOT / "outputs" / "metrics.json").read_text(encoding="utf-8"))
    o = tables["orders"]
    n = o[~o.id_copy & ~o.is_test & (o.status == "DELIVERED") & (o.ist >= "2026-09-28") & (o.hr_ist < 4)]
    n = n.assign(cm=.22 * (n.gmv - n.discount) + n.delivery_fee - 65)
    a = tables["experiment_assignment"].set_index("customer_id").experiment_group
    c = n.groupby("customer_id").agg(k=("order_id", "size"), cm=("cm", "sum")).reindex(a.index).fillna(0)
    t, k = c[a == "free_delivery"], c[a == "control"]
    diff, se = t.cm.mean() - k.cm.mean(), np.sqrt(t.cm.var() / len(t) + k.cm.var() / len(k))
    assert (len(t), len(k)) == (21098, 20902)
    assert diff == pytest.approx(m["waiver_cm"], abs=1e-4) and diff - 1.96 * se == pytest.approx(m["waiver_cm_lo"], abs=1e-3)
    assert 100 * ((t.k > 0).mean() - (k.k > 0).mean()) == pytest.approx(m["conv_diff"], abs=1e-4)
