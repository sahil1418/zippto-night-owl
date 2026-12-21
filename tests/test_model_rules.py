"""The SQL model on a tiny made-up dataset where every right answer can be worked out by hand."""
import json

import pytest

from nightowl import warehouse

ORDER = "order_id,customer_id,store_id,rider_id,city,created_at,source_system,status,gmv,discount,delivery_fee,promo_code,promised_minutes,delivered_minutes,is_test"
ROWS = [
    # 01:00 IST on launch night, written once as IST and once as UTC with another spelling: one order
    "A,C1,S1,R1,Bengaluru,2026-09-28T01:00:00,app,DELIVERED,500.00,0,25,,15,12,False",
    "A,C1,S1,R1,BLR,2026-09-27T19:30:00Z,legacy_pos,DELIVERED,500.00,0,25,,15,12,False",
    # refund booked six hours later, by day, for the night order above
    "A-R,C1,S1,R1,Bengaluru,2026-09-28T07:00:00,app,REFUNDED,-100.00,0,0,,15,,False",
    # 18:30Z is midnight IST, so this is the first minute of the launch
    "B,C2,S1,R1,Bengaluru,2026-09-27T18:30:00Z,legacy_pos,DELIVERED,300.00,0,0,,15,16,False",
    # 18:29Z is 23:59 IST the evening before: delivered, but not post-launch
    "C,C2,S1,R1,Bengaluru,2026-09-27T18:29:00Z,legacy_pos,DELIVERED,300.00,0,15,,10,9,False",
    # the last minute of the night and the first minute of the day
    "D,C1,S1,R1,Bengaluru,2026-09-29T03:59:00,app,DELIVERED,400.00,40,25,SAVE,15,15,False",
    "E,C1,S1,R1,Bengaluru,2026-09-29T04:00:00,app,DELIVERED,400.00,0,15,,10,11,False",
    "F,C1,S1,R1,Bengaluru,2026-09-29T12:00:00,app,CANCELLED,400.00,0,15,,10,,False",
    "G,TEST,S1,R1,Bengaluru,2026-09-29T01:00:00,app,DELIVERED,999.00,0,0,,15,5,True",
]


@pytest.fixture(scope="module")
def tiny(tmp_path_factory):
    d = tmp_path_factory.mktemp("raw")
    files = {
        "orders.csv": "\n".join([ORDER, *ROWS]),
        "stores.csv": "store_id,city,night_enabled\nS1,Bengaluru,True\nS2,Bengaluru,True\nS3,Bengaluru,False",
        "riders.csv": "rider_id,city\nR1,Bengaluru",
        "customers.csv": "customer_id,city,signup_date\nC1,Bengaluru,2026-01-01\nC2,Bengaluru,2026-01-01\nC3,Bengaluru,2026-01-01",
        "experiment_assignment.csv": "customer_id,experiment_group,assigned_at\nC1,control,2026-09-28\nC2,free_delivery,2026-09-28\nC3,free_delivery,2026-09-28",
        "cost_rider_by_hour.csv": "hour,rider_cost_per_order\n" + "\n".join(f"{h},{58 if h < 4 else 35}" for h in range(24)),
        "cost_sheet.json": json.dumps(dict(gross_margin_on_goods=.22, packaging_cost_per_order=7, night_store_cost_per_store_per_night_inr=2300)),
    }
    for name, text in files.items():
        (d / name).write_text(text + "\n", encoding="utf-8")
    return warehouse.connect(d)


def one(db, q):
    return db.sql(q).fetchall()[0][0]


def test_same_order_in_two_formats_counts_once(tiny):
    assert one(tiny, "SELECT count(*) FROM src") - one(tiny, "SELECT count(*) FROM events") == 1


def test_only_real_delivered_orders_remain(tiny):
    assert [r[0] for r in tiny.sql("SELECT order_id FROM orders ORDER BY 1").fetchall()] == ["A", "B", "C", "D", "E"]


def test_midnight_utc_edge_and_launch_edge(tiny):
    assert [r[0] for r in tiny.sql("SELECT order_id FROM post ORDER BY 1").fetchall()] == ["A", "B", "D", "E"]


def test_night_is_half_open_from_midnight_to_four(tiny):
    assert dict(tiny.sql("SELECT order_id, band FROM post").fetchall()) == {"A": "Night", "B": "Night", "D": "Night", "E": "Day"}


def test_refund_follows_its_parent_into_the_night(tiny):
    assert tiny.sql("SELECT band, sum(refund)::DOUBLE FROM post GROUP BY 1 ORDER BY 1").fetchall() == [("Day", 0.0), ("Night", 100.0)]


def test_on_time_includes_the_promised_minute(tiny):
    assert dict(tiny.sql("SELECT order_id, on_time FROM post").fetchall()) == {"A": True, "B": False, "D": True, "E": False}


def test_contribution_by_hand(tiny):
    got = {k: float(v) for k, v in tiny.sql("SELECT order_id, variable_cm FROM post").fetchall()}
    assert got == pytest.approx({"A": .22 * 500 + 25 - 58 - 7, "B": .22 * 300 - 65, "D": .22 * 360 + 25 - 65, "E": .22 * 400 + 15 - 35 - 7})


def test_idle_stores_are_still_charged(tiny):
    """S2 never sells and S1 sells on two nights, yet both stores pay for all 56 nights."""
    assert one(tiny, "SELECT count(*) FROM store_nights") == 2 * 56
    assert one(tiny, "SELECT count(*) FROM ledger WHERE qty = 0") == 2 * 56 - 2
    assert float(one(tiny, "SELECT sum(store_cost) FROM ledger")) == pytest.approx(2 * 56 * 2300)
    assert float(one(tiny, "SELECT sum(store_cost) FROM ledger WHERE dt = DATE '2026-09-28' AND qty = 1 AND band = 'Night'")) == pytest.approx(2300)
    assert float(one(tiny, "SELECT sum(store_cost) FROM ledger WHERE band = 'Day'")) == 0


def test_experiment_counts_customers_who_never_ordered(tiny):
    a = {n: d for n, _, _, d in warehouse.answers(tiny)}[12].iloc[0]
    assert (a.free_delivery, a.control) == (0.5, 2.0)          # B over C2 and C3; A and D over C1
