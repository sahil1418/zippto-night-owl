import streamlit as st

from .. import charts
from ..data import ARM_LABEL, metrics, table
from ..ui import chart, fixed_population, frame, header, kpis, note
from nightowl.formatting import count, inr, money, num, pct


def page():
    M = metrics()
    header("The 86% repeat rate is real, but it is not evidence of a habit",
           "A fixed group of night customers ordering at a steady pace would repeat just as often. Nothing here shows people ordering more because they have ordered before.")
    fixed_population("This page uses every night buyer over eight weeks, split by experiment group. The sidebar filters do not apply. For repeat rate by city, week or store, use Unit economics.")
    kpis([
        ("Night buyers", count(M["night_buyers"]), "of 42,000 customers"),
        ("Repeat rate, paid group", pct(M["actual_repeat_control"], 1), f"no-habit benchmark {pct(M['no_habit_control'], 1)}"),
        ("Repeat rate, free group", pct(M["actual_repeat_free"], 1), f"no-habit benchmark {pct(M['no_habit_free'], 1)}"),
        ("Estimated night segment", pct(M["segment_control"], 1), f"of customers; {pct(M['segment_reached'], 0)} of it already ordered"),
    ])

    st.header("Three tests for a habit")
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("1. Order counts match a no-habit model")
        chart(charts.habit_fit(table("habit_distribution")))
        note("The benchmark is a zero-truncated Poisson: each night customer orders at a constant average rate, and one order never makes the next more likely. If habits were forming, there would be more heavy buyers than the marks show.")
    with right:
        st.subheader("2. The next order never becomes more likely")
        g = table("habit_gaps").assign(k=lambda d: d.order_number.map(lambda v: "5+" if v == 5 else str(v)))
        chart(charts.two_arms(g, "k", "within_28", "After order number", mode="lines+markers", height=300))
        note("Share of buyers ordering again within 28 days, counting only orders with a full 28 days left in the data. A habit would slope upward.")
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("3. Cohorts settle at once and stay flat")
        arm = st.radio("Group", list(ARM_LABEL), format_func=ARM_LABEL.get, horizontal=True, label_visibility="collapsed")
        chart(charts.cohort_heat(table("habit_cohorts"), arm))
        note("Share of each first-order cohort that ordered in later weeks (cohort size in brackets). Read across a row: activity neither builds nor collapses. Late cohorts have few buyers and few weeks of follow-up.")
    with right:
        st.subheader("How soon the second order comes")
        chart(charts.two_arms(table("habit_second_order"), "day", "reordered", "Days since first night order", height=340))
        note(f"Kaplan-Meier estimate, which allows for buyers who joined late. Half reorder within {M['median_days_free_delivery']:.0f} days when delivery is free and {M['median_days_control']:.0f} days when they pay. "
             "This compares buyers only, so it describes; it does not prove cause.")

    st.header("The pool of new night buyers is nearly used up")
    left, right = st.columns([3, 2], gap="large")
    n = table("habit_new_buyers")
    with left:
        chart(charts.signed_bars([f"W{w}" for w in n.week], n.new_buyers, count, horizontal=False, height=260))
        note("First-time night buyers per week.")
    with right:
        st.markdown(f"First-time night buyers fell from {count(n.new_buyers.iloc[0])} in week 1 to {count(n.new_buyers.iloc[-1])} in week 8. The model puts the night segment at about 22% of customers in both groups, and roughly "
                    f"{pct(M['segment_reached'], 0)} of it has already ordered. Within this customer base, growth has to come from more orders per person or from new sign-ups. The offer raised the first a little and did not change the size of the segment.")
        c = table("habit_concentration").iloc[[0, 2, 3, 4]].mul(100)
        c.columns = ["Top share of buyers", "Share of night orders"]
        frame(c, **{"Top share of buyers": "%0", "Share of night orders": "%1"})
        note("Orders are spread widely; no small group carries the service.")

    st.header("Night orders do not replace day orders")
    d = table("daytime")
    t = d.assign(**{"Question": d.question, "Method": d.method, "Result": [f"{num(x.estimate, 3, True)} ({num(x.lo, 3, True)} to {num(x.hi, 3, True)}) {x.unit}" for x in d.itertuples()], "Weakness": d.weakness})
    st.dataframe(t[["Question", "Result", "Weakness", "Method"]], hide_index=True, width="stretch")
    note(f"No method finds clear displacement. At the pessimistic end of the before-and-after comparison, {pct(M['displaced_worst'], 1)} of night orders replaced a day order, worth about {money(M['displaced_worst_rupees'])}. "
         f"There is no daytime bonus either: even the top of the randomised interval ({inr(M['day_cm_hi'])} per user) is below the {inr(-M['waiver_cm'])} the offer lost at night. "
         "Comparing buyers with non-buyers cannot prove cause because buyers chose themselves, and the fee experiment cannot measure the effect of opening at night because every customer had access.")
