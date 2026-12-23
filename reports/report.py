"""The full report. Words live here; numbers come from outputs/."""
from html import escape

import svg
from common import CITIES, CUSTOMERS, LIVE, REPO, M, ci, count, fig, inr, money, num, out, pct, tab

p1 = lambda v: pct(v, 1)
s1 = lambda v: pct(v, 1, True)


def pval(p):
    return "&lt; 0.001" if p < .001 else f"{p:.3f}"


def decision():
    lad = out("scenario_ladder").set_index("option")
    names = {"Free for everyone, 16 stores": "Free delivery for everyone", "As run: half free, 16 stores": "As run: half the customers free",
             "₹25 for everyone, 16 stores": "₹25 for everyone, 16 stores", "₹25, night closed in Gurugram and Hyderabad": "₹25, close Gurugram and Hyderabad",
             "₹25, two stores each in Gurugram and Hyderabad, 10% of their orders lost": "Recommended: ₹25, two stores each there"}
    v = [lad.result[k] for k in names]
    return f"""
<h1>Night delivery has real demand but loses money, and free delivery made it worse</h1>
<p class="by">Zippto Night Owl, eight weeks from 28 September 2026 &nbsp;·&nbsp; Sahil Kumar, IIIT Allahabad &nbsp;·&nbsp; <a href="{LIVE}">Live dashboard</a> &nbsp;·&nbsp; <a href="{REPO}">Code and queries</a></p>
<h2 style="margin-top:0">1. Executive decision</h2>
<p class="lede"><b>Do not expand yet. Charge ₹25 on every night order, and run two night stores instead of four in Gurugram and in Hyderabad.</b> The CFO is right that the service loses money. Growth is right that customers want it. The free-delivery offer, though, bought extra orders from people who were already ordering, and paid more for them than they were worth.</p>
<div class="stats">
<div><b class="neg">{money(M['night_total'])}</b><span>night result over eight weeks, or {inr(M['night_cm'])} per order</span></div>
<div><b>{M['orders_per_store_night']:.0f} of {M['breakeven_orders']:.0f}</b><span>orders a night store gets, against what it needs to break even</span></div>
<div><b class="neg">{money(M['waiver_total'])}</b><span>caused by the offer (95% CI {ci(M['waiver_total_lo'], M['waiver_total_hi'], money)})</span></div>
<div><b>{money(M['plan_total'], True)}</b><span>modelled result of the plan, with a tenth of orders lost in the two cities</span></div>
</div>
{fig("Eight-week night result under each option", svg.bars(list(names.values()), v, [money(x) for x in v], "Eight-week night result by option", highlight=4),
     "“As run” was observed. The others are modelled from the experiment and the cost sheet, and assume a closed store’s ₹2,300 a night really stops.")}
<h3>What each city should do</h3>
{tab(["City", "Decision", "Why"], [
    ["Bengaluru", "Keep four stores at ₹25", f"Paid orders already cover the stores: {money(M['paid_Bengaluru'], True)} modelled, from {money(M['actual_Bengaluru'])}"],
    ["Mumbai", "Keep four stores for a four-week paid test", f"Too close to call at ₹25: {money(M['paid_Mumbai'])} (95% CI {ci(M['paid_lo_Mumbai'], M['paid_hi_Mumbai'], money)})"],
    ["Gurugram, Hyderabad", "Two night stores each, on trial", f"Half as many customers behind each store. At four stores they lose {money(-M['paid_Gurugram'] - M['paid_Hyderabad'])} even at ₹25"],
    ["New cities", "Wait", f"A night store needs about {CUSTOMERS} customers behind it to break even at ₹25"]], widths=["20%", "31%", "49%"])}
<p><b>How firm is this?</b> Ending the offer is firm: it rests on a randomised test, and every method agrees. Cutting stores is a judgement, because no store was closed in the data. Closing both small cities at night is worth almost as much ({money(M['closed_two_total'], True)}), so the two-store trial should be allowed to fail quickly.</p>
"""


def problem():
    return f"""
<h2 class="page" style="margin-top:0">2. Business problem and method</h2>
<p>Zippto opened night delivery (00:00 to 04:00) at 16 of its stores in four cities on 28 September 2026. Half of its {count(M['users_control'] + M['users_free'])} customers were randomly given free night delivery; the other half paid ₹25. Growth wants to expand because most night buyers return. The CFO believes each order loses money. The question is whether to expand, change or stop.</p>
<p>The work ran in five steps: clean the raw orders and prove the cleaning; build one ledger that charges every order and every open store-night; analyse the experiment on all assigned customers; test whether repeat orders show a habit and whether night orders replace day orders; then model the options. </p>
<p>Three words matter in what follows. <b>Observed</b> means counted in the data. <b>Estimated</b> means a randomised comparison with a 95% interval. <b>Modelled</b> means it depends on an assumption, which is stated.</p>
<p>The numbers were built twice, once in SQL and once in separate pandas code. The build stops if the two disagree. Money uses Indian units (1 lakh = 1,00,000).</p>
"""


def quality():
    a = out("dq_audit").set_index("issue")
    pick = ["Mixed UTC and IST timestamps", "City spelling variants", "Duplicates, byte-identical", "Duplicates, hidden by format", "Test orders", "Cancelled orders", "Refund rows", "Refunds dated after the order", "Two different promises", "Extreme baskets"]
    n = lambda v: count(int(v)) if str(v).isdigit() else v
    rows = [[f"<b>{i}</b>", a.detection[i], n(a.rows_affected[i]), f"{n(a.before[i])} → {n(a.after[i])}", a.resolution[i], a.impact[i]] for i in pick]
    c = out("dq_counterfactual")
    cf = [[r.scenario, count(r.delivered_16w), p1(r.night_share_pct), inr(r.night_cm_per_order), pct(r.night_refund_pct), p1(r.lift_pct)] for r in c.itertuples() if "City names" not in r.scenario]
    return f"""
<h2>3. Data quality audit</h2>
<p>{count(M['raw_rows'])} raw rows became <b>{count(M['delivered'])}</b> delivered orders. The order of the steps matters: {count(a.rows_affected['Duplicates, hidden by format'])} of the {count(M['dup_rows'])} duplicates look different in the raw file because one copy is in UTC or spells the city differently, so times and names have to be fixed before duplicates are removed.</p>
{tab(["Issue", "How it was detected", "Rows", "Before → after", "Resolution", "Business impact"], rows, right=(2,), widths=["15%", "19%", "8%", "15%", "18%", "25%"])}
<p class="note">{len(a) - len(pick)} further checks found nothing to fix, including orphan refunds, conflicting copies, unknown stores, wrong fees and night orders before launch. The dashboard’s Data &amp; method page lists all {len(a)}.</p>
<div class="keep"><h3>What each mistake would have cost</h3>
{tab(["If this rule were skipped", "Delivered orders", "Night share", "Night margin", "Night refunds", "Offer lift"], cf, right=(1, 2, 3, 4, 5), hi=0)}
<p>Time zones were the dangerous one. The orders stamped in UTC come from one old system, and reading them as Indian time would have moved {count(M['utc_flips'])} orders between day and night and overstated the loss per order by {100 * (M['dq_cm_utc'] / M['night_cm'] - 1):.0f}%. The city spellings would have split four cities into thirteen.</p></div>
"""


def core():
    rows = [["Delivered orders", count(M["night_orders"]), count(M["day_orders"]), f"Night is {pct(M['night_share'])} of orders"],
            ["Average order value", inr(M["night_aov"]), inr(M["day_aov"]), f"Night baskets are {100 * (1 - M['night_aov'] / M['day_aov']):.0f}% smaller"],
            ["Delivered on time", p1(M["night_on_time"]), p1(M["day_on_time"]), "Not a fair comparison: the promise is 15 minutes at night and 10 by day"],
            ["Delivered in 10 minutes", p1(M["night_within_10"]), p1(M["day_on_time"]), f"On one yardstick night is slower: {M['night_minutes']:.1f} minutes against {M['day_minutes']:.1f}"],
            ["Refunded share of GMV", pct(M["night_refund"]), pct(M["day_refund"]), "Half as high again at night"],
            ["Contribution per order", inr(M["night_cm"]), inr(M["day_cm"]), "Only night orders carry the ₹2,300 store cost"],
            ["Repeat rate, night buyers", pct(M["repeat"]), "", f"{count(M['night_buyers'])} buyers; section 8 explains why this is not a habit"]]
    return f"""
<h2>4. Core business metrics</h2>
{tab(["Since launch", "Night", "Day", "What it means"], rows, right=(1, 2), widths=["22%", "14%", "14%", "50%"])}
"""


def economics():
    b = out("econ_band").set_index("band").loc["Night"]
    n = b.orders
    steps = [("Goods margin", b.goods_margin / n, "total", inr(b.goods_margin / n)), ("Delivery fee", b.fee / n, "step", inr(b.fee / n, sign=True)), ("Rider", -b.rider / n, "step", inr(-b.rider / n)),
             ("Packaging", -b.packaging / n, "step", inr(-b.packaging / n)), ("Before store cost", b.variable_cm / n, "total", inr(b.variable_cm / n)), ("Store cost", -b.store_cost / n, "step", inr(-b.store_cost / n)),
             ("Contribution", b.cm / n, "total", inr(b.cm / n))]
    be = out("econ_breakeven")
    rows = [[r.city, num(r.orders_per_store_night, 1), num(r.breakeven_orders, 1), pct(100 * r.demand_growth_needed, 0, True), inr(r.breakeven_fee, 0), inr(r.breakeven_aov, 0), pct(100 * r.store_cost_cut_needed, 0)] for r in be.itertuples()]
    acc = out("econ_accounting")
    sens = out("econ_sensitivity")
    return f"""
<h2>5. Unit economics</h2>
<p>A night order makes money until the store is paid for. GMV of {inr(M['night_aov'])} leaves {inr(b.goods_margin / n)} after discounts and the 78% cost of goods. The fee adds a little; the rider takes most of it back. What is left, {inr(M['night_unit'])}, does not cover the order’s share of a ₹2,300 store-night.</p>
{fig("Average night order, rupees", svg.waterfall(steps, "Night contribution per order"), f"All {count(896)} store-nights are charged (16 stores × 56 nights). Refunds do not appear in the supplied cost sheet, so they are shown separately below.")}
<p>Two different costs are in play. Rider and packaging stop when an order stops, so a <b>fee or promotion</b> decision should use {inr(M['night_unit'])}. The ₹2,300 stops only when a <b>store</b> closes, and only the part of it that is truly avoidable. Its {inr(M['night_store_per_order'])} share per order is an average, and removing one order saves none of it.</p>
<div class="keep"><h3>What it would take to break even, one lever at a time</h3>
{tab(["City", "Orders per store-night", "Needed", "Extra orders", "or average fee", "or average basket", "or store cost cut"], rows, right=(1, 2, 3, 4, 5, 6), hi=4)}
<p class="note">Each column moves one lever and holds the rest still, including demand, so the fee and basket columns are best cases. The average fee now is {inr(b.fee / n)} because half the customers paid nothing.</p></div>
<div class="two"><div class="keep"><h3>What moves the result most</h3>
{tab(["Driver", "Change in result"], [[r.driver, "± " + money(r.swing)] for r in sens.itertuples()], right=(1,))}</div>
<div class="keep"><h3>If finance counts more strictly</h3>
{tab(["View", "Night", "Day"], [[r.view, inr(r.night), inr(r.day)] for r in acc.itertuples()], right=(1, 2))}</div></div>
<p class="note">Per order. The strict views write off refunded goods, charge Zippto the full discount, or both. Under each of them night still loses and day still earns, so the decision does not turn on this choice.</p>
"""


def cities():
    st = out("econ_stores")
    st["o"] = st.city.map(CITIES.index)
    st = st.sort_values(["o", "store_id"])
    d = out("econ_density").set_index("city")
    b = out("econ_breakeven").set_index("city")
    rows = [[c, money(M[f"actual_{c}"]), inr(b.cm_per_order[c]), count(d.customers[c]), count(d.customers_per_store[c]), num(d.paid_orders_per_customer[c], 2), num(d.paid_orders_per_store_night[c], 1)] for c in CITIES]
    return f"""
<h2>6. City and store profitability</h2>
{fig("Average orders per store-night, by store", svg.store_loads([(r.store_id, r.city, r.orders_per_night) for r in st.itertuples()], M['breakeven_orders'], "Orders per store-night by store"),
     f"Only {M['nights_covering']:.0f}% of store-nights covered their cost. One store of 16, SBEN01, finished ahead, by {money(st.result.max())}. Bengaluru’s own break-even is a little lower, at {b.breakeven_orders['Bengaluru']:.1f}.")}
<p>Gurugram and Hyderabad cause <b>{M['small_city_loss_share']:.0f}% of the loss</b>. Their eight stores look alike, so no single store is to blame. The table shows the reason: customers in every city order at nearly the same rate (p = {M['order_rate_p']:.2f} for any difference), but these cities have half as many customers per store.</p>
{tab(["City", "Night result", "Per order", "Customers", "Customers per store", "Paid orders per customer", "Paid orders per store-night"], rows, right=(1, 2, 3, 4, 5, 6))}
<p>This gives a simple rule for expansion. At ₹25 a store needs {M['paid_breakeven_orders']:.0f} orders a night, which takes about <b>{CUSTOMERS} customers</b>. Bengaluru has more than that per store, Mumbai is on the line, and the other two are far below. Halving their stores lifts them to about {count(round(2 * M['density_Hyderabad'], -2))} each.</p>
<p><b>Can fewer stores carry the orders?</b> Probably. The plan would put {M['plan_load']:.0f} orders a night through each remaining store at most, inside the {st.orders_per_night.max():.0f} that the busiest store averages today, and on-time delivery does not fall on busy nights. {M['multi_store_share']:.0f}% of repeat night buyers have already ordered from more than one store. The data does not hold distances, so longer trips remain a real risk.</p>
<p><b>Closing at 02:00 instead?</b> Orders after 02:00 earn {inr(M['late_hour_cm'], 0)} per store-night before store cost. A shorter shift pays only if it saves more than {100 * M['late_hour_cm'] / 2300:.0f}% of the ₹2,300. The cost sheet does not say, so this is a question for finance.</p>
"""


def experiment():
    e = out("exp_effects")
    f = {"₹": inr, "%": pct, "orders": lambda v, sign=False: num(v, 3, sign)}
    rows = []
    for r in e.itertuples():
        if r.key in ("alloc_cm_order", "night_gmv_user", "day_cm_user"):
            continue
        k = f[r.unit]
        rows.append([r.label + ("\u00a0*" if r.family == "conditional" else ""), k(r.control), k(r.treatment), k(r.diff, sign=True), s1(100 * r.rel), num(r.se, 3), ci(r.lo, r.hi, k), pval(r.p_adj), r.reading])
    bal = out("exp_balance").set_index("check")
    pwr = out("exp_power").set_index("metric")
    rob = out("exp_robustness")
    city = out("exp_city")
    return f"""
<h2>7. Experiment: design, checks and effects</h2>
<p><b>Design.</b> Customers were assigned before launch to pay ₹25 ({count(M['users_control'])}) or nothing ({count(M['users_free'])}). Results compare <b>everyone assigned</b>, including the 79% who never ordered at night, because comparing only buyers would undo the randomisation.</p>
<div class="keep"><h3>Was the split fair?</h3>
{tab(["Check", "Paid", "Free", "p", "Reading"], [
    ["Group sizes against 50:50", count(M['users_control']), count(M['users_free']), pval(M['srm_p']), "No sign of a broken split"],
    ["City mix", "", "", pval(M['city_p']), "Balanced"],
    ["Orders per customer before launch", num(bal.control["Pre-launch orders per user"], 3), num(bal.treatment["Pre-launch orders per user"], 3), pval(bal.p["Pre-launch orders per user"]), "Balanced"],
    ["Account age, days", num(bal.control["Account age in days"], 1), num(bal.treatment["Account age in days"], 1), pval(M['tenure_p']), f"Free accounts are 3 days newer; standardised gap {abs(M['tenure_smd']):.3f}, far below the usual 0.1 limit"],
    ["All checks together", "", "", pval(M['joint_p']), "Borderline, driven by account age; adjusting for it changes nothing"],
    ["Fee charged matches group", "100%", "100%", "", "Nobody crossed over"]], right=(1, 2, 3), widths=["28%", "10%", "10%", "8%", "44%"])}</div>
<h3>Effect of free delivery</h3>
{tab(["Outcome", "Paid", "Free", "Change", "Relative", "SE", "95% interval", "p", "What it means"], rows, right=(1, 2, 3, 4, 5, 7), widths=["19%", "7.5%", "7.5%", "8%", "7.5%", "5.5%", "15%", "7%", "23%"])}
<p class="note">Contribution is before store cost, which the offer cannot change. Welch intervals for averages, two-proportion test for shares, delta method for ratios. p-values are adjusted for testing several outcomes (Holm for the four primary ones, Benjamini-Hochberg for the rest). * These rows look only at people who ordered, a choice made after assignment, so they describe and do not prove cause.</p>
<p><b>What it means for the business.</b> The offer produced about {count(M['extra_orders'])} extra orders. They earned back a third of the {money(M['waiver_fees'])} in fees it gave up, leaving a cost of <b>{money(-M['waiver_total'])}</b>, or {inr(M['cost_per_extra_order'], 0)} per extra order. To pay for itself the offer had to raise orders by {M['breakeven_lift']:.0f}%. Even its best week, at {s1(M['w1_lift'])}, fell short. Conversion moved by {num(M['conv_diff'], 2, True)} points, which is not distinguishable from zero; an increase above about {pwr.mde['Conversion']:.1f} points would very likely have been seen.</p>
<div class="keep"><h3>Could the result be wrong?</h3>
{tab(["Method", "Why it was run", "Extra orders per user", "Contribution per user"], [[r.method, r.why, f"{num(r.orders, 3)} ({ci(r.orders_lo, r.orders_hi, lambda v: num(v, 3))})", f"{inr(r.cm)} ({ci(r.cm_lo, r.cm_hi, inr)})"] for r in rob.itertuples()], widths=["25%", "31%", "19%", "25%"])}
<p>Five methods agree. The offer also lost money in each city, from {inr(city.cm.max())} to {inr(city.cm.min())} per user, and city differences in lift are no larger than chance would give (p = {city.heterogeneity_p[0]:.2f}).</p></div>
<p><b>What this experiment cannot establish.</b> It tested the fee, not night opening, since every customer could order at night. It says nothing about fees above ₹25. The offer never ended, so nobody was observed after losing it. Both groups shared riders; on-time rates match, which is reassuring but not proof.</p>
"""


def habit():
    w = out("exp_weekly")
    d, nb = out("habit_distribution"), out("habit_new_buyers")
    d = d[d.arm == "control"]
    g = out("habit_gaps")
    ser = [("Paid ₹25", svg.PAID, (100 * g[g.arm == "control"].within_28).tolist()), ("Free", svg.FREE, (100 * g[g.arm == "free_delivery"].within_28).tolist())]
    return f"""
<h2>8. Novelty or habit?</h2>
{fig("Extra night orders per customer from free delivery, by week", svg.lift([(r.week, 100 * r.lift, 100 * r.lo, 100 * r.hi) for r in w.itertuples()], "Weekly lift with 95% intervals"), "Lines are 95% intervals.")}
<p><b>The offer’s effect faded.</b> It averaged {s1(M['nov_early_lift'])} in weeks 1 to 4 and {s1(M['nov_late_lift'])} in weeks 5 to 8 (95% CI {ci(M['nov_late_lo'], M['nov_late_hi'], p1)}). The later average is still above zero, so the effect had not simply vanished. Weeks 7 and 8 together show {s1(M['nov_last2_lift'])} ({ci(M['nov_last2_lo'], M['nov_last2_hi'], p1)}), which cannot be told apart from zero. One week alone can only detect a lift of about {M['weekly_mde']:.0f}%, so week 8 should not be read by itself.</p>
<p><b>The {M['repeat']:.0f}% repeat rate is real but does not show a habit.</b> A person who orders three times in eight weeks at a steady, random pace will usually “repeat”. The test is whether customers repeat <i>more</i> than that.</p>
<div class="two">{fig("Order counts match a no-habit model", svg.habit([(str(int(r.orders)) if r.orders < 10 else "10+", 100 * r.actual, 100 * r.expected) for r in d.itertuples()], "Night orders per paid buyer against a no-habit model"))}
{fig("Each order does not make the next more likely", svg.reorder(ser, ["1", "2", "3", "4", "5+"], "Share reordering within 28 days by order number"))}</div>
<ul>
<li>The no-habit model predicts that {p1(M['no_habit_control'])} of paid buyers would repeat. The actual figure is {p1(M['actual_repeat_control'])}. For the free group it is {p1(M['no_habit_free'])} against {p1(M['actual_repeat_free'])}.</li>
<li>The share who order again within 28 days is flat from the first order to the fourth. A forming habit would push it upwards.</li>
<li>About {M['segment_control']:.0f}% of customers are night customers in both groups, and roughly {M['segment_reached']:.0f}% of them have already ordered. New night buyers fell from {count(nb.new_buyers.iloc[0])} in week 1 to {count(nb.new_buyers.iloc[-1])} in week 8.</li>
</ul>
<p>So the better reading is a <b>stable group of night customers</b>, not a growing habit. That is useful: demand looks steady without a subsidy. A true habit test has to take the offer away, and moving everyone to ₹25 does exactly that.</p>
"""


def daytime():
    d = out("daytime")
    k = lambda r: num(r.estimate, 1, True) if abs(r.estimate) > 5 else num(r.estimate, 3, True)
    j = lambda r, v: num(v, 1) if abs(r.estimate) > 5 else num(v, 3)
    rows = [[r.question, r.method, f"{k(r)} ({j(r, r.lo)} to {j(r, r.hi)}) {r.unit}", r.weakness] for r in d.itertuples()]
    return f"""
<h2>9. Do night orders replace day orders?</h2>
<p>If night buyers simply moved a daytime order, the loss would be worse than it looks. Seven comparisons were run because each has a different weakness.</p>
{tab(["Question", "Method", "Estimate (95% interval)", "Weakness"], rows, widths=["27%", "22%", "26%", "25%"])}
<p><b>No method finds clear displacement.</b> At the pessimistic end of the before-and-after comparison, {p1(M['displaced_worst'])} of night orders would have replaced a day order, worth about {money(M['displaced_worst_rupees'])}. Night orders therefore look additional. Free delivery brought no daytime bonus either: counting all 24 hours, it still cost {inr(-M['waiver_24h'])} per user (95% CI {ci(-M['waiver_24h_hi'], -M['waiver_24h_lo'], inr)}). Every customer had night access, so none of this proves what opening at night did.</p>
"""


def forecast():
    h = out("daily_night_orders")
    fc = out("fc_daily")
    hist = h[CITIES].sum(axis=1).tolist()
    bt = out("fc_backtest").pivot(index="model", columns="horizon", values="total_wape").sort_values(28)
    c = out("fc_city")
    return f"""
<h2>10. Four-week forecast</h2>
<p>If nothing changes, expect about <b>{count(M['fc_total'])} night orders</b> from 23 November to 20 December (95% range {ci(M['fc_lo'], M['fc_hi'], count)}), roughly {M['fc_level']:.0f} a night, and a loss near <b>{money(-M['fc_result'])}</b>.</p>
{fig("Daily night orders and forecast", svg.forecast(hist, list(zip(fc.orders, fc.lo80, fc.hi80, fc.lo95, fc.hi95)), [(3, "1 Oct"), (17, "15 Oct"), (34, "1 Nov"), (48, "15 Nov"), (64, "1 Dec"), (78, "15 Dec")], "Daily night orders with a four-week forecast"), "The vertical axis starts at 380.")}
<div class="two"><div class="keep"><h3>Method chosen by back-test</h3>
{tab(["Method", "7-day error", "28-day error"], [[m, p1(100 * r[7]), p1(100 * r[28])] for m, r in bt.head(6).iterrows()], right=(1, 2), hi=0)}</div>
<div class="keep"><h3>By city, current policy</h3>
{tab(["City", "Orders", "95% range"], [[r.city, count(r.orders), ci(r.lo95, r.hi95, count)] for r in c.itertuples()], right=(1, 2))}
{tab(["Policy, next four weeks", "Orders", "Result"], [["Half free, as now", count(M['fc_total']), money(M['fc_result'])], ["₹25 for all", count(M['fc_paid_orders']), money(M['fc_paid_result'])], ["Recommended plan", "", money(M['fc_plan_result'])]], right=(1, 2))}</div></div>
<p class="note">Ten methods were tried on data they had not seen: {M['fc_origins7']} start dates for 7 days and {M['fc_origins28']} for 28. These overlap, so small gaps are ties. The simple 7-day average won, and day of week has no detectable effect (p = {M['fc_dow_p']:.2f}). The intervals held {M['fc_cover7']:.0f}% of the time over 7 days and {M['fc_cover28']:.0f}% over 28. With eight weeks of history, festivals and seasons are not covered. Figures for ₹25 and for the plan are scenarios, not forecasts of a known policy.</p>
"""


def scenarios():
    lad = out("scenario_ladder")
    skip = {"Close night everywhere"}
    rows = [[r.option, count(r.orders), r.stores, money(r.result), r.basis] for r in lad.itertuples() if r.option not in skip]
    return f"""
<h2>11. Scenarios</h2>
{tab(["Eight weeks", "Orders", "Stores", "Night result", "Basis"], rows, right=(1, 2, 3), hi=3, widths=["40%", "10%", "8%", "14%", "28%"])}
<ul>
<li><b>Only the first row was observed.</b> The ₹25 rows scale the paid group’s real behaviour to all customers, so they already include the {100 * (1 - lad.orders[2] / lad.orders[0]):.0f}% drop in orders.</li>
<li><b>₹35 and ₹49 were never tested.</b> They extend a straight line beyond the data and should be used only to design a fee test. Holding demand unchanged at a higher fee would make them look better than they are.</li>
<li><b>Fewer stores.</b> The 10% loss of orders is an assumption. The two-store plan breaks even at {M['spare_Gurugram']:.0f}% lost in Gurugram and {M['spare_Hyderabad']:.0f}% in Hyderabad. Sampling error alone puts the plan between {money(M['plan_lo'])} and {money(M['plan_hi'])}; it does not include the risk in that assumption. The plan also needs at least {M['plan_avoidable_needed']:.0f}% of a closed store’s cost to stop.</li>
<li><b>Closing night everywhere</b> would score zero if all of the ₹2,300 stops. That beats today’s result by {money(-M['night_total'])}, and it is the right comparison if the plan fails.</li>
</ul>
<p>The dashboard’s simulator lets you change the fee, demand, basket, rider cost, stores, orders lost and avoidable share.</p>
"""


def roadmap():
    return f"""
<h2>12. Recommendations and roadmap</h2>
{tab(["When", "Action", "Owner", "Decision rule"], [
    ["This week", "Confirm how much of the ₹2,300 is avoidable, and how refunds and discounts are booked", "Finance", f"The plan falls below zero if less than {M['plan_avoidable_needed']:.0f}% stops"],
    ["This week", "Charge ₹25 to everyone; keep the two original groups labelled", "Product", "If former free users keep ordering more than the paid group for four weeks, a habit formed"],
    ["Weeks 1 to 4", "Choose two night stores each in Gurugram and Hyderabad by delivery distance", "Operations", f"Stop night service in a city that stays under {M['paid_breakeven_orders']:.0f} paid orders per store-night"],
    ["Weeks 1 to 4", "Mumbai paid test with four stores", "Operations", f"Move to three stores if it stays under {M['paid_breakeven_orders']:.0f}; modelled gain {money(M['mumbai3_total'] - M['plan_total'])}"],
    ["Weeks 5 to 8", "Randomise ₹25, ₹35 and ₹49", "Growth", "Pick the fee with the highest contribution per assigned customer, not the most orders"],
    ["After week 8", "Reopen the expansion question", "CFO", f"Open only where a store would have about {CUSTOMERS} customers"]], widths=["13%", "38%", "12%", "37%"])}
<p>To learn what night opening itself is worth, switch it off in matched store areas on rotating weeks and compare 24-hour contribution per customer. This experiment could not measure that.</p>
"""


def ai():
    return f"""
<h2>13. AI judgment and limitations</h2>
<p><b>How AI was used.</b> I set the brief and the rules. Claude (Anthropic’s coding assistant) wrote most of the SQL, Python, tests, charts and first drafts, and ran the audit that produced this version. In the dashboard’s “Ask the data”, AI may only reword a question that fixed rules could not read. The rules calculate every answer, so AI cannot invent a number.</p>
<p><b>How its work was checked.</b> All twelve answers were rebuilt in separate code. Each cleaning rule was switched off in turn to see what it changed. Statistical results were repeated with other methods. The PDFs, the dashboard and the assistant read the same output files, and tests compare them.</p>
<div class="keep"><h3>Mistakes the AI made, and how they were caught</h3>
{tab(["What went wrong", "How it was found", "What changed"], [
    ["An integrity check reported 900 orders with no matching customer, as if data were missing", "Looking at the rows: all 900 were test orders", "Test orders are removed before the check"],
    ["The first memo said the offer’s lift fell “to roughly zero”, based on week 8", f"Pooling weeks 5 to 8 gave {s1(M['nov_late_lift'])}, with an interval above zero", "The claim is now limited to weeks 7 and 8"],
    ["It listed 80% on-time at night and 67% by day without saying the promises differ", "Reading the promise column: 15 minutes at night, 10 by day", "Both are also shown on a 10-minute basis"],
    ["In this audit it assumed that late refund rows hid night refunds", "Running it that way gave 3.71%, not a lower figure. Evening orders’ refunds land after midnight", "The explanation was reversed"],
    ["It chose a 14-day average for the forecast before testing, with ranges that were too narrow", "The back-test preferred 7 days, and the ranges missed too often", "Method and ranges now come from the back-test"]], widths=["37%", "35%", "28%"])}</div>
<div class="two"><div><h3>What AI could not decide</h3><p> Whether ₹2,300 is truly avoidable, whether two stores can serve a city’s streets, and how much loss is acceptable while testing are management questions. The data does not hold the answers.</p></div>
<div><h3>Main limitations</h3>
<ul>
<li>Eight weeks of night data; no season or festival.</li>
<li>No store was closed, so the plan is untested.</li>
<li>The cost sheet omits refunds. The strict view takes the night loss to {inr(-M['both_strict'])} per order.</li>
<li>No distances or stock-outs, so service risk is unknown.</li>
</ul></div></div>
"""


def appendix():
    a = out("answers")
    items = "".join(f'<div class="qa"><p><b>{r.number}. {escape(r.question)}</b></p><p>{escape(r.answer)}</p><p class="note" style="margin:0">{escape(r.method)}</p><pre>{escape(r.sql)}</pre></div>' for r in a.itertuples())
    return f"""
<div class="page"></div><h2 style="margin-top:0">Appendix: the twelve answers and their SQL</h2>
<p>Night is 00:00 to 03:59 IST and launch is 28 September 2026, 00:00 IST. The tables <code>orders</code>, <code>post</code> (since launch), <code>ledger</code> and <code>users</code> are built in <a href="{REPO}/blob/main/sql/model.sql">sql/model.sql</a>. The ledger holds one row per order plus one for any store-night without orders, so every ₹2,300 is charged. <a href="{REPO}/blob/main/ANSWERS.md">ANSWERS.md</a> has the same answers in text form.</p>
{items}
"""


def body():
    return decision() + problem() + quality() + core() + economics() + cities() + experiment() + habit() + daytime() + forecast() + scenarios() + roadmap() + ai() + appendix()
