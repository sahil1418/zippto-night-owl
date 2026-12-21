import streamlit as st

from .. import charts
from ..data import metrics, table
from ..ui import chart, fixed_population, frame, header, kpis, note
from nightowl.formatting import count, inr, money, num, pct


def _f(v, unit, sign=False):
    return inr(v, sign=sign) if unit == "₹" else pct(v, 2, sign) if unit == "%" else num(v, 3, sign)


def _p(p):
    return "< 0.001" if p < .001 else f"{p:.3f}"


def scorecard(e):
    kind = {"primary": "Primary", "secondary": "Secondary", "conditional": "Conditional"}
    rows = list(e.itertuples())
    t = e.assign(**{
        "Outcome": e.label, "Type": e.family.map(kind), "Paid": [_f(r.control, r.unit) for r in rows], "Free": [_f(r.treatment, r.unit) for r in rows],
        "Difference": [_f(r.diff, r.unit, True) for r in rows], "Relative": [pct(100 * r.rel, 1, True) for r in rows], "Std. error": [_f(r.se, r.unit) for r in rows],
        "95% interval": [f"{_f(r.lo, r.unit)} to {_f(r.hi, r.unit)}" for r in rows], "p, adjusted": e.p_adj.map(_p), "Significant": e.significant.map({True: "Yes", False: "No"}),
        "What it means": e.reading, "Method": e.method})
    return t[["Outcome", "Paid", "Free", "Difference", "Relative", "95% interval", "p, adjusted", "Significant", "Type", "What it means", "Std. error", "Method"]]


def page():
    M, e = metrics(), table("exp_effects")
    header("Free delivery bought more orders from the same people, at a loss",
           f"It needed {M['breakeven_lift']:.0f}% more orders to pay for the ₹25 it gave away. It got {M['lift']:.1f}% overall, and {M['w1_lift']:.0f}% in its best week.")
    fixed_population()
    kpis([
        ("Night orders per user", pct(M["lift"], 1, True), f"95% CI {pct(M['lift_lo'], 1)} to {pct(M['lift_hi'], 1)}"),
        ("Customers ordering at night", num(M["conv_diff"], 2, True) + " pts", f"95% CI {num(M['conv_lo'])} to {num(M['conv_hi'])}; not significant"),
        ("Night contribution per user", inr(M["waiver_cm"]), f"95% CI {inr(M['waiver_cm_lo'])} to {inr(M['waiver_cm_hi'])}"),
        ("Cost of the offer", money(M["waiver_total"]), f"95% CI {money(M['waiver_total_lo'])} to {money(M['waiver_total_hi'])}"),
    ])

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("The lift faded by about two thirds")
        chart(charts.lift(table("exp_weekly")))
        note(f"Bars are 95% intervals. Weeks 1 to 4 averaged {pct(M['nov_early_lift'], 1, True)} and weeks 5 to 8 {pct(M['nov_late_lift'], 1, True)} (95% CI {pct(M['nov_late_lo'], 1)} to {pct(M['nov_late_hi'], 1)}). "
             f"The late average is still above zero, so the effect shrank before it vanished. Weeks 7 and 8 together show {pct(M['nov_last2_lift'], 1, True)} (95% CI {pct(M['nov_last2_lo'], 1)} to {pct(M['nov_last2_hi'], 1)}), "
             "which cannot be told apart from zero.")
    with right:
        st.subheader("Relative effect on each outcome")
        chart(charts.forest(e))
        note("Change in the free group relative to the paid group. Contribution here is before store cost. Grey dots have intervals that include zero.")

    st.header("Scorecard")
    st.dataframe(scorecard(e), hide_index=True, width="stretch", height=528)
    note("Primary and secondary outcomes compare all assigned customers, so the difference is causal. Conditional outcomes look only at customers who ordered, a choice made after assignment, so read them as description. "
         "p-values are Holm-adjusted for the four primary outcomes and Benjamini-Hochberg-adjusted for the rest.")

    st.header("Could the result be wrong?")
    a, b = st.tabs(["Was the split fair?", "Do other methods agree?"])
    with a:
        bal = table("exp_balance")[["check", "control", "treatment", "smd", "p", "p_holm", "method"]].copy()
        bal.columns = ["Check", "Paid", "Free", "Std. difference", "p", "p, adjusted", "Method"]
        for c in ("Paid", "Free", "Std. difference"):
            bal[c] = ["–" if v != v else count(v) if abs(v) >= 1000 else num(v, 3) for v in bal[c]]
        frame(bal, **{"p": "3", "p, adjusted": "3"})
        note(f"One check stands out. Accounts in the free group are 3 days newer on average, which also pulls the joint test to p = {M['joint_p']:.3f}. The standardised difference is {abs(M['tenure_smd']):.3f}, well under the usual "
             "0.1 warning level. It does not survive adjustment for nine checks, and controlling for it changes nothing. Every night fee matched the assigned group, so nobody crossed over.")
    with b:
        r = table("exp_robustness")
        t = r.assign(**{"Method": r.method, "Why": r.why, "Extra orders per user": [f"{num(x.orders, 3)} ({num(x.orders_lo, 3)} to {num(x.orders_hi, 3)})" for x in r.itertuples()],
                        "Contribution per user": [f"{inr(x.cm)} ({inr(x.cm_lo)} to {inr(x.cm_hi)})" for x in r.itertuples()]})
        st.dataframe(t[["Method", "Why", "Extra orders per user", "Contribution per user"]], hide_index=True, width="stretch")
        note("CUPED is a standard step, but it does not help here: past day orders do not predict night orders, so there is no variance to remove.")

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Every city lost money on the offer")
        c = table("exp_city")
        t = c.assign(**{"City": c.city, "Order lift": [f"{pct(100 * x.lift, 1, True)} ({pct(100 * x.lift_lo, 1)} to {pct(100 * x.lift_hi, 1)})" for x in c.itertuples()],
                        "Contribution per user": [f"{inr(x.cm)} ({inr(x.cm_lo)} to {inr(x.cm_hi)})" for x in c.itertuples()]})
        st.dataframe(t[["City", "Order lift", "Contribution per user"]], hide_index=True, width="stretch")
        note(f"City differences are no larger than chance would produce (p = {c.heterogeneity_p[0]:.2f}), so there is no case for keeping the offer in one city.")
    with right:
        st.subheader("What the test could detect")
        w = table("exp_power")
        t = w.assign(**{"Outcome": w.metric, "Smallest detectable effect": [inr(x.mde) if x.unit == "₹" else f"{x.mde:.3f} {x.unit}" for x in w.itertuples()], "As % of paid group": [pct(100 * x.mde_rel, 1) for x in w.itertuples()]})
        st.dataframe(t[["Outcome", "Smallest detectable effect", "As % of paid group"]], hide_index=True, width="stretch")
        note(f"80% power at the 5% level. A conversion gain above roughly 1.1 points would very likely have shown up. A single week can only detect a lift of about {M['weekly_mde']:.0f}%.")

    st.header("What this experiment cannot tell us")
    st.markdown("""- **Whether night delivery itself is worth having.** Everyone could order at night; only the fee was random. That needs some areas with night delivery switched off.
- **Whether habits last.** The offer never ended during the test, so nobody was observed after losing it.
- **The effect of fees above ₹25.** Only ₹0 and ₹25 were tried.
- **Shared-rider effects.** Both groups used the same riders. On-time rates match (80.3% and 80.4%), which is reassuring but not proof.""")
    with st.expander("Proposed follow-up tests", expanded=True):
        st.markdown("""1. **Withdrawal test for habit.** On one date charge ₹25 to everyone, keep the two original groups labelled, and compare night orders per user for four more weeks. If a habit formed, the former free group stays above the paid group.
2. **Fee ladder.** Randomise customers to ₹25, ₹35 and ₹49 for four weeks. Decide on contribution per assigned user, not on orders.
3. **Availability holdout.** Switch night delivery off in matched store areas on rotating weeks and compare 24-hour contribution per customer. Only this test measures the value of opening at night.""")
