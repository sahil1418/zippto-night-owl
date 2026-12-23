import pandas as pd
import streamlit as st

from .. import charts
from ..data import CITIES, metrics, table
from ..ui import chart, frame, header, kpis, note
from nightowl.formatting import count, inr, money, pct
from nightowl.scenarios import simulate

DEFAULTS = dict(s_fee=25, s_demand=0, s_aov=0, s_rider=58, s_avoid=100, s_loss=10, s_lift="Eight-week average", s_Bengaluru=4, s_Mumbai=4, s_Gurugram=2, s_Hyderabad=2)


def page():
    M = metrics()
    header(f"Expect about {count(M['fc_total'])} night orders in the next four weeks, and a loss near {money(-M['fc_result'])} if nothing changes",
           "Demand has settled at roughly 505 orders a night. The bigger question is price and store count, so the simulator below lets you change both.")
    st.header("Four-week forecast, current policy")
    h = table("daily_night_orders").copy()
    h["dt"] = pd.to_datetime(h.dt)
    h["n"] = h[CITIES].sum(axis=1)
    fc = table("fc_daily").copy()
    fc["dt"] = pd.to_datetime(fc.dt)
    chart(charts.forecast(h, fc))
    note("The vertical axis starts at 380 to make daily movement visible.")
    left, right = st.columns(2, gap="large")
    with left:
        w = table("fc_weekly")[["period", "orders", "lo95", "hi95"]].copy()
        w.columns = ["Period from 23 Nov", "Orders", "95% low", "95% high"]
        frame(w, **{"Orders": "0", "95% low": "0", "95% high": "0"})
        c = table("fc_city").copy()
        c["load"] = c.orders / 28 / 4
        c.columns = ["City", "Orders", "95% low", "95% high", "Per store"]
        frame(c, **{"Orders": "0", "95% low": "0", "95% high": "0", "Per store": "1"})
        note("Per store is the average orders in one store on one night.")
    with right:
        b = table("fc_backtest").pivot(index="model", columns="horizon", values="total_wape").mul(100).reset_index().sort_values(28)
        b.columns = ["Method", "Error, 7-day total", "Error, 28-day total"]
        frame(b, **{"Error, 7-day total": "%1", "Error, 28-day total": "%1"})
    note(f"Ten methods were tested on data they had not seen ({M['fc_origins7']} start dates for 7 days, {M['fc_origins28']} for 28 days; these overlap, so treat small gaps as ties). The plain 7-day average won. It gives the same number as the weekday-matched version, and day of week has no detectable effect (p = {M['fc_dow_p']:.2f}). "
         f"The intervals held {pct(M['fc_cover7'], 0)} of the time over 7 days and {pct(M['fc_cover28'], 0)} over 28. They assume the current half-free policy.")

    st.header("Scenario simulator")
    note("Modelled, not observed. It scales the paid group's behaviour to all customers and applies the cost sheet. Results are for eight weeks. It opens on the recommended plan.")
    for k, v in DEFAULTS.items():
        st.session_state.setdefault(k, v)
    a, b, c = st.columns(3, gap="large")
    with a:
        fee = st.slider("Night delivery fee (₹)", 0, 50, step=5, key="s_fee")
        lift = st.selectbox("How strongly fee changes demand", ["Eight-week average", "Weeks 5 to 8 only"], key="s_lift", help="The fee effect faded. The later, weaker response is the better guide to a permanent fee.")
        demand = st.slider("Other change in demand (%)", -30, 50, step=5, key="s_demand")
    with b:
        aov = st.slider("Change in average basket (%)", -20, 40, step=5, key="s_aov")
        rider = st.slider("Rider cost per order (₹)", 30, 70, step=1, key="s_rider")
        avoid = st.slider("Share of closed stores' cost that really stops (%)", 0, 100, step=10, key="s_avoid")
    with c:
        loss = st.slider("Orders lost in cities where stores close (%)", 0, 50, step=5, key="s_loss")
        q = st.columns(2)
        stores = {city: q[i % 2].number_input(f"{city} stores", 0, 4, step=1, key=f"s_{city}") for i, city in enumerate(CITIES)}
        q[0].button("Reset simulator", on_click=lambda: st.session_state.update(DEFAULTS))
    inp = table("scenario_inputs")
    s = simulate(inp, fee=fee, stores=stores, leakage={k: 1.0 if n == 0 else loss / 100 for k, n in stores.items() if n < 4}, demand=demand / 100, aov=aov / 100, rider=rider, avoidable=avoid / 100,
                 lift=inp.late_lift[0] if lift.startswith("Weeks") else None)
    res = s.result.sum()
    kpis([("Night result", money(res), f"as run: {money(M['night_total'])}"), ("Change", money(res - M["night_total"], True), "against the eight weeks observed"), ("Night orders", count(s.orders.sum()), f"as run: {count(M['night_orders'])}"),
          ("Busiest city load", f"{s.orders_per_store_night.max():.0f}", "orders per store-night; highest store average today is 46")])
    if fee > 25:
        st.warning("The experiment tested ₹0 and ₹25 only. Results above ₹25 extend a straight line beyond the evidence.", icon=":material/warning:")
    if s.orders_per_store_night.max() > 50:
        st.warning("At least one city is above 50 orders per store-night on average. Single nights have reached 66, but no store has sustained that load.", icon=":material/warning:")
    left, right = st.columns([2, 3], gap="large")
    with left:
        chart(charts.signed_bars(s.city, s.result))
    with right:
        t = s[["city", "stores", "orders", "result", "unit_margin", "orders_per_store_night", "breakeven_orders"]].copy()
        t.columns = ["City", "Stores", "Orders", "Result", "Margin per order", "Per store-night", "Needed"]
        frame(t, **{"Orders": "0", "Margin per order": "₹2", "Per store-night": "1", "Needed": "1", "Result": "₹0"})

    note("Margin per order is before store cost. Needed is the orders per store-night that cover the store.")

    st.header("If both plan risks happen together")
    r = table("plan_risk")
    g = r.pivot(index="orders_lost", columns="cost_stops", values="result")[[1.0, .9, .8, .7]]
    g.insert(4, "need", 100 * r.groupby("orders_lost").needed_for_profit.first())
    g = g.reset_index()
    g["orders_lost"] *= 100
    g.columns = ["Orders lost", "All store cost stops", "90% stops", "80% stops", "70% stops", "Needed to break even"]
    frame(g, **{"Orders lost": "%0", "Needed to break even": "%0", **{c: "₹0" for c in g.columns[1:5]}})
    note(f"Eight-week result of the recommended plan: ₹25 for everyone, two stores each in Gurugram and Hyderabad. All {len(r)} cases beat keeping four stores at ₹25 ({money(r.four_stores[0])}), but only {(r.result > 0).sum()} make a profit. "
         "The ranges are assumptions; the data measures neither risk.")

    st.header("What moves the result most")
    d = table("econ_sensitivity")[["driver", "swing", "result_if_better", "result_if_worse"]].copy()
    d.columns = ["Driver", "Swing", "Result if better", "Result if worse"]
    frame(d, **{"Swing": "₹0", "Result if better": "₹0", "Result if worse": "₹0"})
    note(f"Eight-week night result as run, moving one driver and holding demand still. No single 10% improvement closes a {money(-M['night_total'])} gap, which is why the plan combines a fee with fewer stores.")
