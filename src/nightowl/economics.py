"""Unit economics from the contribution ledger. Ratios are always rebuilt from sums."""
import pandas as pd
from scipy import stats

from .config import CITIES, NIGHTS
from .scenarios import PLAN_LEAKAGE, PLAN_STORES, simulate

SUMS = ["gmv", "refund", "discount", "goods_margin", "fee", "net_revenue", "rider", "packaging", "variable_cm", "store_cost", "cm"]
_sel = "sum(qty)::BIGINT orders, " + ", ".join(f"sum({c})::DOUBLE {c}" for c in SUMS) + ", sum(on_time)::BIGINT on_time"


def table(db, keys, where="TRUE"):
    d = db.sql(f"SELECT {keys}, {_sel} FROM ledger WHERE {where} GROUP BY ALL ORDER BY ALL").df()
    d["cm_per_order"] = d.cm / d.orders
    return d


def base_cube(db):
    """Additive facts behind every dashboard number: store x week x hour x arm, no customer ids."""
    return db.sql(f"""
      SELECT city, store_id, (date_diff('day', DATE '2026-09-28', wk) // 7 + 1)::INT AS week,
             coalesce(hr, 0)::INT AS hr, coalesce(arm, 'none') AS arm, {_sel},
             count(*) FILTER (WHERE delivered_minutes <= 10)::BIGINT AS within_10
      FROM ledger GROUP BY 1, 2, 3, 4, 5 ORDER BY 1, 2, 3, 4, 5""").df().round(4)


def scenario_inputs(db, x):
    rows = []
    pooled = x.n[x.t == 1].mean() / x.n[x.t == 0].mean() - 1
    late = x.late[x.t == 1].mean() / x.late[x.t == 0].mean() - 1
    for c in CITIES:
        s = x[(x.city == c)]
        k = s[s.t == 0]
        paid = db.sql(f"SELECT avg(goods_margin)::DOUBLE FROM post WHERE band='Night' AND arm='control' AND city='{c}'").fetchall()[0][0]
        stores = db.sql(f"SELECT count(*) FROM stores WHERE night_enabled AND city='{c}'").fetchall()[0][0]
        actual = db.sql(f"SELECT sum(qty)::INT, sum(cm)::DOUBLE FROM ledger WHERE band='Night' AND city='{c}'").fetchall()[0]
        rows.append(dict(city=c, users=len(s), night_stores=stores, actual_orders=actual[0], actual_result=actual[1],
                         paid_orders_per_user=k.n.mean(), paid_goods_margin=paid,
                         paid_cm_se=k.n_cm.sem() * len(s), lift=pooled, late_lift=late))
    return pd.DataFrame(rows)


def breakeven(db):
    d = table(db, "city", "band='Night'").set_index("city").loc[CITIES]
    tot = d.sum(numeric_only=True).to_frame("All cities").T
    d = pd.concat([d, tot])
    nights = pd.Series([4 * NIGHTS] * 4 + [16 * NIGHTS], index=d.index)
    o = d.orders
    unit = d.variable_cm / o
    need = 2300 / unit
    have = o / nights
    return pd.DataFrame(dict(
        orders_per_store_night=have, contribution_per_order=unit, breakeven_orders=need, demand_growth_needed=need / have - 1,
        store_cost_per_order=d.store_cost / o, cm_per_order=d.cm / o, aov=d.gmv / o,
        breakeven_aov=(d.gmv / o) - (d.cm / o) / .22, average_fee=d.fee / o, breakeven_fee=d.fee / o - d.cm / o,
        store_cost_cut_needed=1 - d.variable_cm / d.store_cost)).rename_axis("city").reset_index()


def density(x, inputs):
    """Why cities differ: customers order at much the same rate, but share a different number of stores."""
    d = inputs[["city", "users", "night_stores"]].rename(columns={"users": "customers"})
    margin = inputs.paid_goods_margin + 25 - 65
    d["customers_per_store"] = d.customers / d.night_stores
    d["paid_orders_per_customer"] = inputs.paid_orders_per_user
    d["paid_orders_per_store_night"] = d.customers_per_store * d.paid_orders_per_customer / NIGHTS
    d["customers_needed_per_store"] = 2300 * NIGHTS / (d.paid_orders_per_customer * margin)
    paid = x[x.t == 0]
    d["order_rate_p"] = stats.f_oneway(*[g.n for _, g in paid.groupby("city")]).pvalue
    return d


def stores(db):
    return db.sql("""
      SELECT city, store_id, sum(n)::INT AS orders, avg(n) AS orders_per_night, max(n)::INT AS busiest_night,
             sum(variable_cm)::DOUBLE AS variable_cm, sum(fixed)::DOUBLE AS store_cost, (sum(variable_cm) - sum(fixed))::DOUBLE AS result,
             ((sum(variable_cm) - sum(fixed)) / sum(n))::DOUBLE AS cm_per_order,
             100 * avg((variable_cm >= fixed)::INT) AS nights_covering_cost_pct
      FROM store_nights GROUP BY ALL ORDER BY result""").df()


def late_hours(db):
    """02:00-04:00 only pays if keeping the shift open costs less than what those hours earn."""
    d = db.sql("""SELECT city, count(*) FILTER (WHERE hr >= 2) AS late_orders, sum(variable_cm) FILTER (WHERE hr >= 2)::DOUBLE AS late_cm,
                  count(*) AS orders FROM post WHERE band = 'Night' GROUP BY 1 ORDER BY 1""").df()
    d = pd.concat([d, pd.DataFrame([dict(city="All cities", **d.sum(numeric_only=True))])])
    nights = d.city.map(lambda c: 16 * NIGHTS if c == "All cities" else 4 * NIGHTS)
    d["share_of_orders"] = d.late_orders / d.orders
    d["cm_per_store_night"] = d.late_cm / nights
    d["saving_needed_pct"] = 100 * d.cm_per_store_night / 2300
    return d


def capacity(db):
    """On-time rate by how busy the store was that night."""
    return db.sql("""
      WITH p AS (SELECT n.n, p.on_time FROM post p JOIN store_nights n ON p.band = 'Night' AND n.store_id = p.store_id AND n.dt = p.dt)
      SELECT CASE WHEN n < 20 THEN '10-19' WHEN n < 30 THEN '20-29' WHEN n < 40 THEN '30-39' WHEN n < 50 THEN '40-49' ELSE '50-66' END AS orders_that_night,
             count(*) AS orders, 100 * avg(on_time::INT) AS on_time_pct FROM p GROUP BY 1 ORDER BY 1""").df()


def sensitivity(db):
    """Change in the eight-week night result when one driver moves and everything else stays put."""
    d = table(db, "band", "band='Night'").iloc[0]
    o = d.orders
    rows = [("Night orders ±10%", .1 * d.variable_cm), ("Average basket ±10%", .1 * d.goods_margin),
            ("Rider cost ±10%", .1 * d.rider), ("Store cost ±10%", .1 * d.store_cost),
            ("Average fee ±₹5", 5 * o), ("Discounts ±10%", .1 * .22 * d.discount)]
    s = pd.DataFrame(rows, columns=["driver", "swing"])
    s["result_if_better"], s["result_if_worse"] = d.cm + s.swing, d.cm - s.swing
    return s.sort_values("swing", ascending=False)


def accounting(db):
    """The cost sheet is silent on refunds and gentle on discounts. What if finance is stricter?"""
    d = table(db, "band").set_index("band")
    rows = []
    for name, note, f in [
        ("Cost sheet as supplied", "Published answer to Q6", lambda r: r.cm),
        ("Lost margin on refunds", "22% of refunded GMV removed", lambda r: r.cm - .22 * r.refund),
        ("Refunds fully written off", "Refund paid out and goods not recovered", lambda r: r.cm - r.refund),
        ("Zippto funds discounts in full", "Cost sheet charges only 22% of each discount rupee", lambda r: r.cm - .78 * r.discount),
        ("Both strict views", "Refunds written off and discounts fully funded", lambda r: r.cm - r.refund - .78 * r.discount)]:
        rows.append(dict(view=name, note=note, night_total=f(d.loc["Night"]), night=f(d.loc["Night"]) / d.loc["Night"].orders,
                         day=f(d.loc["Day"]) / d.loc["Day"].orders))
    return pd.DataFrame(rows)


def ladder(inputs, late=None):
    """Named operating choices for one eight-week period."""
    two = PLAN_STORES
    none = {c: 0 for c in CITIES}
    rows = [dict(option="As run: half free, 16 stores", result=inputs.actual_result.sum(), orders=inputs.actual_orders.sum(), stores=16, basis="Observed")]

    def add(name, basis, **kw):
        s = simulate(inputs, **kw)
        rows.append(dict(option=name, result=s.result.sum(), orders=s.orders.sum(), stores=int(s.stores.sum()), basis=basis,
                         **{f"result_{c}": v for c, v in zip(s.city, s.result)}))
    add("Free for everyone, 16 stores", "Modelled from the experiment", fee=0)
    add("₹25 for everyone, 16 stores", "Modelled from the experiment", fee=25)
    add("₹25, two stores each in Gurugram and Hyderabad, 10% of their orders lost", "Modelled; the 10% is an assumption", fee=25, stores=two, leakage=PLAN_LEAKAGE)
    add("Same plan, no orders lost", "Modelled; upper case", fee=25, stores=two)
    add("Same plan, 20% of their orders lost", "Modelled; stress case", fee=25, stores=two, leakage={c: .2 for c in two})
    add("Plan plus Mumbai at three stores, 10% of its orders lost", "Modelled; second step, only after the paid test", fee=25,
        stores={**two, "Mumbai": 3}, leakage={**PLAN_LEAKAGE, "Mumbai": .10})
    add("₹25, night closed in Gurugram and Hyderabad", "Modelled", fee=25, stores={"Gurugram": 0, "Hyderabad": 0}, leakage={"Gurugram": 1, "Hyderabad": 1})
    add("Close night everywhere", "Zero by construction if store cost stops", fee=25, stores=none, leakage={c: 1 for c in none})
    add("₹35 for everyone, 16 stores", "Extrapolated beyond the tested fee", fee=35)
    add("₹49 for everyone, 16 stores", "Extrapolated beyond the tested fee", fee=49)
    return pd.DataFrame(rows)
