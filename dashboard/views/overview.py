import streamlit as st

from .. import charts
from ..data import metrics, summarise, table
from ..ui import chart, frame, header, kpis, note, nowrap, scope, selection
from nightowl.formatting import count, inr, money, pct

OPTIONS = {
    "Free for everyone, 16 stores": "Free for everyone",
    "As run: half free, 16 stores": "As run (observed)",
    "₹25 for everyone, 16 stores": "₹25 for everyone",
    "₹25, night closed in Gurugram and Hyderabad": "₹25, close both small cities",
    "₹25, two stores each in Gurugram and Hyderabad, 10% of their orders lost": "Recommended plan",
    "Plan plus Mumbai at three stores, 10% of its orders lost": "Plan, then Mumbai at 3 stores",
}


def recommendation(M):
    st.markdown(nowrap(f"""<div class="decision"><p class="t">Recommendation: charge ₹25, halve the night stores in Gurugram and Hyderabad, and hold expansion</p>
<p>Modelled night result per eight weeks: {money(M['night_total'])} today, about {money(M['plan_total'], True)} under the plan if those two cities lose a tenth of their orders ({money(M['plan_stress'], True)} if they lose a fifth).</p>
<ol><li><b>All cities:</b> end free night delivery. It cost {money(-M['waiver_total'])}, and its lift was no longer detectable by weeks 7 and 8.</li>
<li><b>Bengaluru:</b> keep four stores; it turns positive at ₹25. <b>Mumbai:</b> run a four-week paid test; it sits close to zero.</li>
<li><b>Gurugram and Hyderabad:</b> run two night stores each instead of four. Close night service there if paid volume stays under {M['paid_breakeven_orders']:.0f} orders per store-night.</li></ol></div>"""), unsafe_allow_html=True)


def page():
    M, sel = metrics(), selection()
    header("Night delivery loses money because too few orders share each store's cost",
           f"Each night order earns {inr(M['night_unit'])} after rider and packaging, then carries {inr(M['night_store_per_order'])} of store cost. The free-delivery offer made the gap wider.")
    recommendation(M)

    st.header("Performance")
    scope(sel)
    r = summarise(sel).iloc[0]
    if not r.orders > 0:
        st.info("No delivered orders match these filters. Night orders exist only at the 16 night stores. Widen the store or hour band, or reset the filters.")
        return
    night = sel.band.startswith("Night")
    other = summarise(sel.but(band="Day 04-24" if night else "Night 00-04")).iloc[0]
    vs = "day" if night else "night"
    kpis([
        ("Delivered orders", count(r.orders), f"{vs}: {count(other.orders)}"),
        ("GMV", money(r.gmv), f"net {money(r.net_gmv)}"),
        ("Average order value", inr(r.aov), f"{vs}: {inr(other.aov)}"),
        ("Contribution per order", inr(r.cm_per_order), f"{vs}: {inr(other.cm_per_order)}"),
        ("Repeat rate", pct(r.repeat_pct, 1), f"{count(r.buyers)} buyers"),
        ("On-time rate", pct(r.on_time_pct, 1), f"in 10 min: {pct(r.within_10_pct, 1)}"),
    ])
    kpis([
        ("Total contribution", money(r.cm), "profit or loss after all costs"),
        ("Before store cost", inr(r.unit_margin), "per order"),
        ("Store cost", inr(r.store_per_order), "per order"),
        ("Refund rate", pct(r.refund_pct), f"{vs}: {pct(other.refund_pct)}"),
    ])

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Total contribution by city")
        c = summarise(sel, "city").sort_values("cm")
        chart(charts.signed_bars(c.index, c.cm, hover=[f"{i}<br>{money(x.cm)} total<br>{inr(x.cm_per_order)} per order<br>{count(x.orders)} orders" for i, x in c.iterrows()]))
    with right:
        st.subheader("Contribution per order by week")
        w = summarise(sel, "week")
        chart(charts.weekly_line(w.index, w.cm_per_order, inr, zero=True, height=224))
    with st.expander("Data behind these charts"):
        t = c.reset_index()[["city", "orders", "aov", "cm_per_order", "cm"]]
        t.columns = ["City", "Orders", "AOV", "Per order", "Total contribution"]
        frame(t, **{"Orders": "0", "AOV": "₹2", "Per order": "₹2", "Total contribution": "₹0"})
        t = w.reset_index()[["week", "orders", "cm_per_order", "cm"]]
        t.columns = ["Week", "Orders", "Per order", "Total contribution"]
        frame(t, **{"Orders": "0", "Per order": "₹2", "Total contribution": "₹0"})

    st.header("What the evidence says")
    a, b, c = st.columns(3, gap="large")
    a.markdown(f"**The CFO is right about the loss.** Only {M['nights_covering']:.0f}% of the 896 store-nights covered their ₹2,300 cost, and one store of 16 made money overall. "
               f"Gurugram and Hyderabad cause {M['small_city_loss_share']:.0f}% of the loss: each store there has about {count(round((M['density_Gurugram'] + M['density_Hyderabad']) / 2, -2))} customers and needs about {count(round(M['customers_needed'], -2))}.")
    b.markdown(f"**Growth is right that demand is real.** Daytime orders did not fall after launch, so night orders look additive. Free delivery added {M['lift']:.1f}% more orders per customer.")
    c.markdown(f"**But the offer did not build a habit.** It brought no measurable new buyers, its lift faded from {M['w1_lift']:.0f}% in week 1 until weeks 7 and 8 showed none we can detect, and the {M['repeat']:.0f}% repeat rate is what steady night customers would show anyway.")

    st.header("Options compared")
    note("Eight-week night result. “As run” was observed. The rest are modelled from the experiment and the cost sheet, and assume a closed store's night cost really stops.")
    d = table("scenario_ladder").set_index("option").loc[list(OPTIONS)]
    chart(charts.signed_bars(list(OPTIONS.values()), d.result, hover=[f"{o}<br>{money(x.result)}<br>{count(x.orders)} orders, {x.stores} stores" for o, x in d.iterrows()]))

    left, right = st.columns(2, gap="large")
    left.subheader("Risks")
    left.markdown(f"""- The two-store plan depends on keeping most orders. It breaks even at {M['spare_Gurugram']:.0f}% lost in Gurugram and {M['spare_Hyderabad']:.0f}% in Hyderabad.
- The ₹2,300 may include rent or salaries that do not stop when a store closes at night. The plan needs at least {M['plan_avoidable_needed']:.0f}% of it to stop. If both go wrong at once, see the combined table under Forecast & scenarios.
- If refunded goods are written off and discounts are fully Zippto-funded, the night loss is {inr(-M['both_strict'])} per order, not {inr(-M['night_cm'])}.""")
    right.subheader("Opportunities")
    right.markdown(f"""- On-time delivery does not fall on busy nights, so fuller stores look feasible.
- A fee test above ₹25 is worth running. Removing ₹25 raised volume by only {M['lift']:.0f}%.
- Mumbai could move to three stores after its paid test, worth another {money(M['mumbai3_total'] - M['plan_total'])} with 10% of its orders lost.""")
