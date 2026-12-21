import pandas as pd
import streamlit as st

from .. import charts
from ..data import ARM_LABEL, CITIES, metrics, summarise, table
from ..ui import chart, frame, header, note, scope, selection
from nightowl.config import BANDS
from nightowl.formatting import count, inr, money, pct

MEASURES = {
    "Contribution per order": ("cm_per_order", inr), "Total contribution": ("cm", money), "Orders": ("orders", count), "GMV": ("gmv", money),
    "Average order value": ("aov", inr), "Repeat rate": ("repeat_pct", lambda v: pct(v, 1)), "On-time rate": ("on_time_pct", lambda v: pct(v, 1)), "Refund rate": ("refund_pct", pct),
}
DRILL = {"City": "city", "Store": "store_id", "Hour": "hr", "Week": "week", "Experiment group": "arm"}


def bridge(r):
    """The full chain from GMV to contribution, per order and in total."""
    n = r.orders
    lines = [("GMV", r.gmv), ("Discounts", -r.discount), ("Cost of goods (78%)", -(r.gmv - r.discount - r.goods_margin)), ("Goods margin (22%)", r.goods_margin),
             ("Delivery fees", r.fee), ("Net revenue", r.net_revenue), ("Rider", -r.rider), ("Packaging", -r.packaging),
             ("Before store cost", r.variable_cm), ("Night store cost", -r.store_cost), ("Contribution", r.cm)]
    return pd.DataFrame([(k, inr(v / n), money(v)) for k, v in lines], columns=["Step", "Per order", "Total"])


def drill(sel):
    st.subheader("Drill down")
    a, b = st.columns(2)
    name = a.selectbox("Measure", list(MEASURES), key="drill_measure")
    dim = b.selectbox("Break down by", list(DRILL), index=1, key="drill_dim")
    key, fmt = MEASURES[name]
    d = summarise(sel.but(arms=()) if dim == "Experiment group" else sel, DRILL[dim])
    d = d[d.orders > 0]
    if d[key].isna().all():
        st.info("Repeat rate by hour is not published for a single store. Choose another breakdown or clear the store filter.")
        return
    d = d.assign(label=[f"{int(i):02d}:00" if dim == "Hour" else f"W{i}" if dim == "Week" else ARM_LABEL.get(i, i) for i in d.index])
    ordered = dim in ("Hour", "Week")
    o = d if ordered else d.sort_values(key)
    horizontal = not ordered and len(o) <= 16
    chart(charts.signed_bars(o.label, o[key], fmt, horizontal=horizontal, height=max(170, 30 * len(o) + 40) if horizontal else 320))
    cols = {"label": dim, "orders": "Orders", "gmv": "GMV", "aov": "AOV", "unit_margin": "Before store cost", "store_per_order": "Store cost", "cm_per_order": "Per order", "cm": "Total contribution",
            "repeat_pct": "Repeat %", "on_time_pct": "On-time %", "refund_pct": "Refund %"}
    out = d[list(cols)].rename(columns=cols).reset_index(drop=True)
    with st.expander("Table and download"):
        frame(out, **{"Orders": "0", "GMV": "₹0", "AOV": "₹2", "Before store cost": "₹2", "Store cost": "₹2", "Per order": "₹2", "Total contribution": "₹0",
                      "Repeat %": "1", "On-time %": "1", "Refund %": "%2"})
        st.download_button("Download CSV", out.to_csv(index=False).encode("utf-8-sig"), f"night-owl-{DRILL[dim]}.csv", "text/csv")
    note("Every ratio is rebuilt from sums inside the filter. Each order keeps the share of store cost it was given in the full data, so filtering to one group or hour does not re-spread the cost.")


def page():
    M, sel = metrics(), selection()
    header(f"A night store needs about {M['breakeven_orders']:.0f} orders to pay for itself; the average one gets {M['orders_per_store_night']:.0f}",
           "Riders, packaging and goods cost about the same per order in every city. What differs is how many orders share each ₹2,300 store-night.")
    scope(sel)
    r = summarise(sel).iloc[0]
    if not r.orders > 0:
        st.info("No delivered orders match these filters. Reset them in the sidebar to continue.")
        return

    st.header("From basket to contribution")
    left, right = st.columns([3, 2], gap="large")
    with left:
        chart(charts.waterfall(r))
        note("Per order, for the current filters. Goods margin is 22% of GMV after discounts.")
    with right:
        st.dataframe(bridge(r), hide_index=True, width="stretch", height=422)

    st.header("Break-even by city")
    t = table("econ_breakeven")[["city", "orders_per_store_night", "breakeven_orders", "demand_growth_needed", "breakeven_fee", "breakeven_aov", "store_cost_cut_needed"]].copy()
    t["demand_growth_needed"] *= 100
    t["store_cost_cut_needed"] *= 100
    t.columns = ["City", "Orders per store-night", "Needed", "Extra demand needed", "Or average fee of", "Or average basket of", "Or store cost cut"]
    frame(t, **{"Orders per store-night": "1", "Needed": "1", "Extra demand needed": "%0", "Or average fee of": "₹0", "Or average basket of": "₹0", "Or store cost cut": "%0"})
    note("Night, all eight weeks, as run; the filters do not apply. Each column changes one lever and holds the others still, including demand, so the fee and basket columns are best cases. "
         "The average fee today is ₹11.58 because half the customers paid nothing.")

    st.subheader("Why Gurugram and Hyderabad are thin")
    k = table("econ_density").copy()
    p = k.order_rate_p[0]
    k = k.drop(columns="order_rate_p")
    k.columns = ["City", "Customers", "Night stores", "Customers per store", "Paid orders per customer", "Paid orders per store-night", "Customers needed per store"]
    frame(k, **{"Customers": "0", "Customers per store": "0", "Paid orders per customer": "3", "Paid orders per store-night": "1", "Customers needed per store": "0"})
    note(f"Customers order at much the same rate in every city (p = {p:.2f} for any difference), so the gap comes from having half as many customers behind each store. At ₹25 a night store needs roughly {count(round(M['customers_needed'], -2))} registered customers. "
         "That is the test any new city should pass before it opens at night. It assumes new customers behave like today's.")

    st.header("Where and when")
    st.subheader("Contribution per order by city and hour")
    lo, hi = BANDS[sel.band]
    names = list(sel.cities or CITIES)
    base = sel.but(store="") if hi - lo <= 4 else sel.but(store="", band="All hours")
    chart(charts.hour_heat(pd.concat([summarise(base.but(cities=(c,)), "hr").reset_index().assign(city=c) for c in names]), names))
    note("Daytime orders carry no night store cost and earn close to ₹97 everywhere, so the losses sit entirely between 00:00 and 03:59.")
    drill(sel)

    st.header("Which costs can actually be avoided")
    st.markdown(f"""| Cost | Per night order | Stops if one order is lost | Stops if the store closes at night |
|---|---|---|---|
| Rider | ₹58.00 | Yes | Yes |
| Packaging | ₹7.00 | Yes | Yes |
| Night store cost | {inr(M['night_store_per_order'])}, allocated | No | Only the part finance confirms is avoidable |

So fee and promotion decisions should use the {inr(M['night_unit'])} an order earns before store cost, and store decisions should use the whole ₹2,300.""")

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Busy nights are not slower")
        c = table("econ_capacity").copy()
        c.columns = ["Orders in the store that night", "Orders", "On time"]
        frame(c, **{"Orders": "0", "On time": "%1"})
        note("This supports running fewer, fuller stores. It cannot show what happens beyond 66 orders a night or with longer trips.")
    with right:
        st.subheader("Closing at 02:00")
        h = table("econ_late_hours").set_index("city").loc["All cities"]
        st.markdown(f"Orders after 02:00 earn {inr(h.cm_per_store_night, 0)} per store-night before store cost. A shorter shift pays only if it saves more than {h.saving_needed_pct:.0f}% of the ₹2,300. "
                    "The cost sheet does not say how much of that cost varies with hours, so ask finance first.")
    st.subheader("If finance is stricter than the cost sheet")
    acc = table("econ_accounting")[["view", "note", "night", "day", "night_total"]].copy()
    acc.columns = ["View", "What changes", "Night per order", "Day per order", "Night total"]
    frame(acc, **{"Night per order": "₹2", "Day per order": "₹2", "Night total": "₹0"})
