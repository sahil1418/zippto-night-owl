"""The submission report: CFO memo, then the twelve business questions, each beside the query that answers it."""
import re
from html import escape

import memo
import report as R
import svg
from common import CITIES, CUSTOMERS, LIVE, REPO, ROOT, M, ci, fig, inr, money, num, out, pct, tab

p1, s1 = R.p1, R.s1
n = lambda v: f"{v:,.0f}"                     # counts are written as in the submitted answers
ANS = out("answers").set_index("number")


def queries():
    """The SQL as it stands in the repository. The report cannot show a query that is not there."""
    parts = re.split(r"^-- (\d\d) \|.*\n", (ROOT / "sql" / "answers.sql").read_text(encoding="utf-8"), flags=re.M)
    sql = {int(k): v.strip() for k, v in zip(parts[1::2], parts[2::2])}
    for k, v in sql.items():
        if " ".join(v.split()).rstrip(";") != " ".join(ANS.sql[k].split()).rstrip(";"):
            raise SystemExit(f"Question {k}: the query in sql/answers.sql is not the one behind the published answer")
    return sql


SQL = queries()


def q(k, meaning):
    return f"""<div class="ask"><h3><span class="no">Q{k}</span>{escape(ANS.question[k])}</h3>
<p class="ans">{escape(ANS.answer[k]).replace("; ", " &nbsp;·&nbsp; ")}</p>
<p>{meaning}</p>
<pre>{escape(SQL[k])}</pre></div>"""


def glance():
    says = {1: "The base for every figure below", 2: "The two largest cities bring 64% of sales", 3: "About one order in six", 4: "Night baskets are 17% smaller",
            5: "Different promises: 15 minutes at night, 10 by day", 6: "The average night order loses money", 7: "Gurugram is close behind", 8: "High, but it does not show a habit",
            9: "Half as high again at night", 10: "A plain DISTINCT would catch only 1,133", 11: "All from one older system", 12: "Real, but it needed 66% to pay for itself"}
    rows = [[k, escape(ANS.question[k]), f"<b>{escape(ANS.answer[k])}</b>", says[k]] for k in ANS.index]
    return f"""
<div class="page"></div><h1>Night Owl: the twelve business questions, answered</h1>
<p class="by">Sahil Kumar, IIIT Allahabad &nbsp;·&nbsp; Eight weeks from 28 September 2026 &nbsp;·&nbsp; <a href="{LIVE}">Live dashboard</a> &nbsp;·&nbsp; <a href="{REPO}">Repository</a></p>
<p class="lede"><b>Do not expand night delivery yet.</b> Customers want it, but the average night order loses {inr(-M['night_cm'])} because too few orders share each store’s cost, and free delivery widened the gap.</p>
{tab(["", "Question", "Answer", "What it means"], rows, widths=["4%", "33%", "36%", "27%"])}
<p class="note">Night is 00:00 to 03:59 IST. Launch is 28 September 2026. The next pages take each question in turn and print the query from <a href="{REPO}/blob/main/sql/answers.sql">sql/answers.sql</a> under its answer. The queries read tables built by <a href="{REPO}/blob/main/sql/model.sql">sql/model.sql</a>: <code>src</code> (raw rows), <code>events</code> (duplicates removed), <code>orders</code> (clean and delivered), <code>post</code> (since launch), <code>ledger</code> (orders plus store cost) and <code>users</code>. An automated test runs every query on the raw data and compares the result with this document.</p>
"""


def issues(a):
    """M1: every issue found, the rows it touched, the count before and after, and the fix."""
    pick = ["Mixed UTC and IST timestamps", "City spelling variants", "Duplicates, byte-identical", "Duplicates, hidden by format", "Test orders", "Cancelled orders", "Refund rows", "Refunds dated after the order", "Two different promises", "Extreme baskets"]
    v = lambda x: n(int(x)) if str(x).isdigit() else x
    rows = [[f"<b>{i}</b>", a.detection[i], n(a.rows_affected[i]), f"{v(a.before[i])} → {v(a.after[i])}", a.resolution[i]] for i in pick]
    return f"""<h3>Every issue found, in the order it was fixed</h3>
{tab(["Issue", "How it was found", "Rows", "Before → after", "Fix"], rows, right=(2,), widths=["21%", "29%", "9%", "18%", "23%"])}
<p class="note">Where the count does not change, rows were corrected or explained, not removed. The other {len(a) - len(pick)} checks, such as orphan refunds, unknown stores and conflicting copies, found nothing to fix.</p>"""


def buildup():
    """M2: GMV to contribution for each hour band, then contribution per order by band and city."""
    b, c = out("econ_band").set_index("band"), out("econ_city_band").set_index(["band", "city"])
    per = lambda f: [f(b.loc[k]) / b.orders[k] for k in ("Night", "Day")]
    line = lambda name, f, **k: [name, *[inr(x, **k) for x in per(f)]]
    rows = [line("GMV", lambda r: r.gmv), line("less discount", lambda r: -r.discount), line("less cost of goods (78%)", lambda r: r.goods_margin - (r.gmv - r.discount)), line("plus delivery fee", lambda r: r.fee, sign=True),
            [f"<b>{x}</b>" for x in line("Net revenue", lambda r: r.net_revenue)], line("less rider", lambda r: -r.rider), line("less packaging", lambda r: -r.packaging), line("less night store cost", lambda r: -r.store_cost),
            line("Contribution per order", lambda r: r.cm)]
    city = [[x, inr(c.cm_per_order["Night", x]), inr(c.cm_per_order["Day", x])] for x in CITIES] + [["All cities", inr(b.cm_per_order["Night"]), inr(b.cm_per_order["Day"])]]
    h = out("econ_hour").set_index("hr").cm_per_order
    night = [h[i] for i in range(4)]
    assert max(night) < 0 and (c.cm_per_order["Night"] < 0).all()
    return f"""<p><b>Are night orders margin-positive? No.</b> They earn money before store cost and lose it after, in every city and in every hour from 00:00 to 03:59 ({inr(max(night))} to {inr(min(night))} per order).</p>
<div class="two"><div class="keep"><h3>From GMV to margin, per order</h3>{tab(["", "Night", "Day"], rows, right=(1, 2), hi=len(rows) - 1)}</div>
<div class="keep"><h3>Margin per order by city and hour band</h3>{tab(["City", "Night 00-04", "Day"], city, right=(1, 2), hi=len(city) - 1)}<p class="note">The cost sheet gives no store cost for the day, so the day figure is not a like-for-like comparison.</p></div></div>"""


def balance():
    """M4: was the split random?"""
    b = out("exp_balance").set_index("check")
    r = lambda k: R.pval(b.p[k])
    return f"""<div class="keep"><h3>Was the split random?</h3>
{tab(["Check", "Paid ₹25", "Free", "p"], [
    ["Customers assigned", n(M["users_control"]), n(M["users_free"]), r("Sample ratio (50:50)")],
    ["City mix", "", "", r("City mix")],
    ["Orders per customer before launch", num(b.control["Pre-launch orders per user"], 3), num(b.treatment["Pre-launch orders per user"], 3), r("Pre-launch orders per user")],
    ["Average order value before launch", inr(b.control["Pre-launch AOV"]), inr(b.treatment["Pre-launch AOV"]), r("Pre-launch AOV")],
    ["Account age, days", num(b.control["Account age in days"], 1), num(b.treatment["Account age in days"], 1), r("Account age in days")]], right=(1, 2, 3), widths=["46%", "18%", "18%", "18%"])}
<p class="note">Mostly yes. Account age differs by three days, which is tiny (standardised gap {abs(M['tenure_smd']):.3f}; 0.1 is the usual limit), and adjusting for it leaves the result unchanged. With several checks, one low p-value is not surprising (p = {M['tenure_p_holm']:.3f} after correction).</p></div>"""


def data():
    a, f = out("dq_audit").set_index("issue"), out("dq_funnel").set_index("step")
    c = out("dq_counterfactual").set_index("scenario")
    r = lambda k: a.rows_affected[k]
    show = [("UTC timestamps read as IST", "Night margin", inr(c.night_cm_per_order["UTC timestamps read as IST"]), inr(M["night_cm"])),
            ("UTC timestamps read as IST", "Night share", p1(c.night_share_pct["UTC timestamps read as IST"]), p1(M["night_share"])),
            ("Only byte-identical duplicates removed", "Delivered orders", n(c.delivered_16w["Only byte-identical duplicates removed"]), n(M["delivered"])),
            ("Cancelled orders kept", "Night margin", inr(c.night_cm_per_order["Cancelled orders kept"]), inr(M["night_cm"])),
            ("Refunds dated by refund row, not parent order", "Night refunds", pct(c.night_refund_pct["Refunds dated by refund row, not parent order"]), pct(M["night_refund"])),
            ("Lift per buyer instead of per assigned user", "Offer lift", p1(c.lift_pct["Lift per buyer instead of per assigned user"]), p1(M["lift"]))]
    return f"""
<h2 class="page">Can the data be trusted?</h2>
{q(1, f"{n(M['raw_rows'])} raw rows, less {n(M['dup_rows'])} duplicates, {n(f.removed['Without test orders'])} test orders, {n(f.removed['Without cancellations'])} cancellations and {n(f.removed['Delivered orders'])} refund rows. Refunds are attached to the order they belong to, not counted as orders.")}
{q(10, f"{n(r('Duplicates, byte-identical'))} are exact copies. The other {n(r('Duplicates, hidden by format'))} look different because one copy is in UTC or spells the city another way. They are found only if times and city names are fixed first.")}
{q(11, f"An older system, <code>legacy_pos</code>, stamps UTC while the app stamps Indian time. Read as Indian time, {n(M['utc_flips'])} rows would land in the wrong part of the day. The evidence that they are UTC: before launch, when night delivery did not exist, 3,438 orders would appear between midnight and 4 am. After converting there are none.")}
{issues(a)}
<div class="keep"><h3>What wrong cleaning would have done</h3>
{tab(["Mistake", "Figure", "Would show", "Correct"], [list(x) for x in show], right=(2, 3), widths=["46%", "20%", "17%", "17%"])}
<p class="note">{len(a)} checks were run in all. The full log is in <a href="{REPO}/blob/main/docs/DATA_QUALITY.md">docs/DATA_QUALITY.md</a>.</p></div>
"""


def sales():
    b = out("econ_city_band")
    t = b.assign(net=b.gmv - b.refund).groupby("city").net.sum()
    nb = b[b.band == "Night"].set_index("city")
    return f"""
<h2>How big is night delivery?</h2>
{q(2, f"In Indian units: Bengaluru ₹{t['Bengaluru'] / 1e7:.2f} crore, Mumbai ₹{t['Mumbai'] / 1e7:.2f} crore, Gurugram ₹{t['Gurugram'] / 1e7:.2f} crore, Hyderabad ₹{t['Hyderabad'] / 1e7:.2f} crore. Refunds are deducted, and the city comes from the store because the raw file spells four cities thirteen ways.")}
{q(3, f"That is {n(M['night_orders'])} of {n(M['orders_post'])} orders in eight weeks: {', '.join(f'{c} {n(nb.orders[c])}' for c in CITIES)}. Popular, but popularity alone does not pay for a store.")}
{q(4, f"A night basket is {inr(M['day_aov'] - M['night_aov'])} smaller. At a 22% margin that is about {inr(.22 * (M['day_aov'] - M['night_aov']), 0)} less to cover a rider who costs {inr(58, 0)} at night against about {inr(35, 0)} by day.")}
"""


def service():
    return f"""
<h2>Is the service good?</h2>
{q(5, f"Night looks better only because it promises less: 15 minutes, against 10 by day. Held to 10 minutes, night manages {p1(M['night_within_10'])}. The average night delivery takes {M['night_minutes']:.1f} minutes and the average day delivery {M['day_minutes']:.1f}.")}
{q(9, "Every refund is booked exactly six hours after its order, so each one is counted in the hour of the original order. Counted at the refund’s own time, night would wrongly show " + pct(out("dq_counterfactual").set_index("scenario").night_refund_pct["Refunds dated by refund row, not parent order"]) + ".")}
"""


def money_section():
    b = out("econ_band").set_index("band").loc["Night"]
    k = b.orders
    steps = [("Goods margin", b.goods_margin / k, "total", inr(b.goods_margin / k)), ("Delivery fee", b.fee / k, "step", inr(b.fee / k, sign=True)), ("Rider", -b.rider / k, "step", inr(-b.rider / k)),
             ("Packaging", -b.packaging / k, "step", inr(-b.packaging / k)), ("Before store cost", b.variable_cm / k, "total", inr(b.variable_cm / k)), ("Store cost", -b.store_cost / k, "step", inr(-b.store_cost / k)), ("Contribution", b.cm / k, "total", inr(b.cm / k))]
    be, d = out("econ_breakeven").set_index("city"), out("econ_density").set_index("city")
    rows = [[c, inr(be.cm_per_order[c]), money(M[f"actual_{c}"]), num(be.orders_per_store_night[c], 1), num(be.breakeven_orders[c], 1), n(d.customers_per_store[c]), num(d.paid_orders_per_customer[c], 2)] for c in CITIES]
    acc = out("econ_accounting").set_index("view").night
    return f"""
<h2>Does night delivery make money?</h2>
{q(6, f"Contribution is 22% of (GMV − discount) + delivery fee − rider − ₹7 packaging − store cost. All 896 store-nights (16 stores × 56 nights) are charged ₹2,300, busy or quiet. The query divides total by orders, so a night without orders would still add its cost.")}
{fig("Where the money goes on an average night order", svg.waterfall(steps, "Night contribution per order"), f"The order itself earns {inr(M['night_unit'])}. The store share turns it into a loss. In total, night lost {money(-M['night_total'])} in eight weeks.")}
{buildup()}
{q(7, f"Gurugram is close at {inr(be.cm_per_order['Gurugram'])}. Together the two cities cause {M['small_city_loss_share']:.0f}% of the loss.")}
<div class="keep"><h3>Why those two cities</h3>
{tab(["City", "Per order", "Eight-week result", "Orders per store-night", "Needed", "Customers per store", "Paid orders per customer"], rows, right=(1, 2, 3, 4, 5, 6))}
<p>Customers order at nearly the same rate everywhere. Gurugram and Hyderabad simply have half as many customers per store. At ₹25 a night store needs about <b>{CUSTOMERS} customers</b>, which is the test any new city should pass.</p>
<p class="note">The cost sheet does not mention refunds. If they are written off the loss is {inr(-acc['Refunds fully written off'])} per order; if discounts are also fully Zippto-funded, {inr(-acc['Both strict views'])}. Night loses in every version.</p></div>
"""


def customers():
    d = out("habit_distribution")
    d = d[d.arm == "control"]
    w = out("exp_weekly")
    e = out("exp_effects").set_index("key")
    f = {"₹": inr, "%": pct, "orders": lambda v, sign=False: num(v, 3, sign)}
    pick = ["conversion", "orders_user", "orders_buyer", "aov", "night_cm_order", "night_cm_user", "total_cm_user"]
    rows = []
    for k in pick:
        r = e.loc[k]
        g = f[r.unit]
        d_ = (lambda v, sign=False: num(v, 2, sign) + " pts") if r.unit == "%" else g
        rows.append([r.label + ("\u00a0*" if r.family == "conditional" else ""), g(r.control), g(r.treatment), d_(r["diff"], sign=True), ci(r.lo, r.hi, d_), R.pval(r.p_adj)])
    return f"""
<h2>Do customers come back out of habit?</h2>
{q(8, f"{n(M['night_buyers'])} people bought at night. The rate is high, but it does not show a growing habit. Steady customers ordering at random would repeat {p1(M['no_habit_control'])} of the time in the paid group; the real figure is {p1(M['actual_repeat_control'])}.")}
{fig("Paid buyers by number of night orders, against a model with no habit", svg.habit([(str(int(r.orders)) if r.orders < 10 else "10+", 100 * r.actual, 100 * r.expected) for r in d.itertuples()], "Night orders per paid buyer against a no-habit model", w=660, h=170), "If a habit were forming, the bars on the right would stand above the black marks. They do not.")}
<h2>Did free delivery work?</h2>
{q(12, f"Everyone assigned is counted, including the 79% who never ordered at night, because dropping them would undo the randomisation. The 95% interval for the lift is {ci(M['lift_lo'], M['lift_hi'], p1)}.")}
{balance()}
<div class="keep"><h3>What the offer changed: conversion, frequency, AOV and margin</h3>
{tab(["Outcome", "Paid ₹25", "Free", "Change", "95% interval", "p"], rows, right=(1, 2, 3, 5), widths=["36%", "12%", "12%", "12%", "19%", "9%"])}
<p class="note">Contribution is before store cost, which the offer cannot change. p-values are adjusted for testing several outcomes. * These rows compare only people who ordered, so they describe the change and do not prove its cause.</p></div>
<p><b>It raised orders and lost money.</b> The offer gave up {money(M['waiver_fees'])} in fees and cost {money(-M['waiver_total'])} after counting the extra orders (95% CI {ci(-M['waiver_total_hi'], -M['waiver_total_lo'], money)}). It needed {M['breakeven_lift']:.0f}% more orders to pay for itself. The extra orders came from people already buying at night; no increase in new buyers was detected.</p>
{fig("Extra night orders per customer from free delivery, by week", svg.lift([(r.week, 100 * r.lift, 100 * r.lo, 100 * r.hi) for r in w.itertuples()], "Weekly lift with 95% intervals"), f"Weeks 1 to 4 averaged {s1(M['nov_early_lift'])}, weeks 5 to 8 {s1(M['nov_late_lift'])}. Weeks 7 and 8 together, {s1(M['nov_last2_lift'])}, cannot be told apart from zero.")}
<div class="keep"><h3>Could this result be wrong?</h3>
<ul>
<li><b>Chance:</b> unlikely. Five methods give nearly the same effect, and the group sizes are what a fair split would give (p = {M['srm_p']:.2f}).</li>
<li><b>Uneven groups:</b> accounts in the free group are three days newer (p = {M['tenure_p']:.3f}). Adjusting for it changes nothing.</li>
<li><b>Shared riders:</b> extra free orders could have slowed paying customers. On-time rates match in both groups, which is reassuring but not proof.</li>
<li><b>Scope:</b> it tested the fee. Everyone could order at night, so it cannot say whether opening at night was worthwhile.</li>
</ul></div>
"""


def risk():
    r = out("plan_risk")
    g = r.pivot(index="orders_lost", columns="cost_stops", values="result")
    need = r.groupby("orders_lost").needed_for_profit.first()
    rows = [[f"{100 * x:.0f}% of orders lost", *[inr(g[a][x], 0) for a in (1.0, .9, .8, .7)], f"{100 * need[x]:.0f}%"] for x in g.index]
    if not (r.result > r.four_stores).all():
        raise SystemExit("The text says the plan beats four stores in every case; it no longer does")
    return f"""<div class="keep"><h2>What if both risks happen together?</h2>
{tab(["Eight-week result of the plan", "All store cost stops", "90% stops", "80% stops", "70% stops", "Needed to break even"], rows, right=(1, 2, 3, 4, 5), hi=2, widths=["25%", "17%", "13%", "13%", "13%", "19%"])}
<p><b>The saving is safer than the profit.</b> All {len(r)} cases beat keeping four stores at ₹25 ({money(r.four_stores[0])}), but only {(r.result > 0).sum()} make a profit. The ranges are assumptions, not measurements.</p></div>"""


def action():
    lad = out("scenario_ladder").set_index("option")
    h, fc, d = out("daily_night_orders"), out("fc_daily"), out("daytime").set_index("method").loc["Raw comparison after launch"]
    keep = ["As run: half free, 16 stores", "Free for everyone, 16 stores", "₹25 for everyone, 16 stores", "₹25, two stores each in Gurugram and Hyderabad, 10% of their orders lost", "Same plan, 20% of their orders lost", "₹25, night closed in Gurugram and Hyderabad"]
    rows = [[k, n(lad.orders[k]), lad.stores[k], money(lad.result[k]), lad.basis[k]] for k in keep]
    return f"""
<h2>What should Zippto do?</h2>
{tab(["Eight weeks", "Orders", "Stores", "Night result", "Basis"], rows, right=(1, 2, 3), hi=3, widths=["42%", "10%", "8%", "14%", "26%"])}
<ol>
<li><b>Charge ₹25 on every night order.</b> This is firm: it rests on the randomised test and saves {money(M['paid_gain'])} per eight weeks.</li>
<li><b>Run two night stores instead of four in Gurugram and in Hyderabad, as a trial.</b> This is a judgement, because no store was closed in the data. It stops paying if Gurugram loses more than {M['spare_Gurugram']:.0f}% of its orders or Hyderabad more than {M['spare_Hyderabad']:.0f}%, or if less than {M['plan_avoidable_needed']:.0f}% of a closed store’s ₹2,300 really stops. The next table takes both risks together.</li>
<li><b>Keep Bengaluru, test Mumbai for four weeks, open nowhere new.</b> Close night service in a city that stays under {M['paid_breakeven_orders']:.0f} paid orders per store-night.</li>
</ol>
{risk()}
<h2>What happens next if nothing changes?</h2>
<p>Expect about {n(M['fc_total'])} night orders in the next four weeks (95% range {ci(M['fc_lo'], M['fc_hi'], n)}) and a loss near {money(-M['fc_result'])}. Ten forecasting methods were compared on weeks they had not seen, and a simple 7-day average won. Charging ₹25 to everyone cuts the four-week loss to about {money(-M['fc_paid_result'])}.</p>
{fig("Daily night orders and forecast", svg.forecast(h[CITIES].sum(axis=1).tolist(), list(zip(fc.orders, fc.lo80, fc.hi80, fc.lo95, fc.hi95)), [(3, "1 Oct"), (17, "15 Oct"), (34, "1 Nov"), (48, "15 Nov"), (64, "1 Dec"), (78, "15 Dec")], "Daily night orders with a four-week forecast"), "The vertical axis starts at 380. Eight weeks of history cannot show festivals or seasons.")}
<h2>Do night users order more during the day too?</h2>
<p><b>No, not detectably.</b> Night buyers and other customers place about the same number of day orders (difference {num(d.estimate, 3, True)} per customer, 95% interval {num(d.lo, 3)} to {num(d.hi, 3)}, p = {d.p:.2f}). Night orders do not clearly replace day orders either, in seven comparisons. At worst {p1(M['displaced_worst'])} of night orders do, worth about {money(M['displaced_worst_rupees'])}.</p>
<p><b>Ask the data.</b> The dashboard has a <a href="{LIVE}ask">chat</a> that answers plain-English questions, such as “which city loses the most and why?”. Fixed rules calculate every number. AI may only reword a question the rules cannot read.</p>
<h2 class="page" style="margin-top:0">AI judgment and limitations</h2>
<p><b>Where AI helped.</b> I set the brief and the rules. Claude, Anthropic’s coding assistant, wrote most of the SQL, Python, tests, charts and first drafts. It was most useful for writing each calculation twice and for trying many variations quickly.</p>
<p><b>How it was checked.</b> The answers were rebuilt in separate pandas code, and the build stops if the two disagree. Each cleaning rule was switched off in turn to see what it changed, and five methods were compared for the experiment.</p>
<p><b>Where it was wrong.</b> Five examples; <a href="{REPO}/blob/main/docs/AI_JUDGMENT.md">docs/AI_JUDGMENT.md</a> lists all nine.</p>
{tab(["A mistake the AI made", "How it was caught", "What changed"], [
    ["It reported 900 orders with no matching customer, as if data were missing", "The rows were read: all 900 were test orders", "Test orders are removed before the check"],
    ["It wrote that the offer’s lift fell “to roughly zero”, from week 8 alone", f"Weeks 5 to 8 together gave {s1(M['nov_late_lift'])}, clearly above zero", "The claim is limited to weeks 7 and 8"],
    ["It listed on-time rates without saying that the promises differ", "The promise column: 15 minutes at night, 10 by day", "Night is also shown against 10 minutes"],
    ["It assumed that refunds booked late were hiding night refunds", "Running it that way gave a higher night rate, 3.71%, not a lower one", "The explanation was reversed"],
    ["It chose a 14-day average for the forecast before testing it", "The back-test preferred 7 days, and actual results missed its range too often", "Method and range now come from the back-test"]], widths=["39%", "34%", "27%"])}
<p><b>What AI could not decide.</b> Whether ₹2,300 really stops when a store closes, whether two stores can serve a city’s streets, and how much loss is acceptable while testing. The data does not hold those answers, so they are listed as risks.</p>
<p><b>Limits.</b> Eight weeks of night data, with no festival or season. No store was closed, so the store plan is a model. The data has no distances, so service risk from fewer stores is unknown. Fees above ₹25 were never tested.</p>
<p class="note">More depth, including all robustness checks, the forecast back-test and sensitivity tables: <a href="{REPO}/blob/main/Night-Owl.pdf">full analysis report</a>.</p>
"""


def body():
    return f'<div class="memo">{memo.body()}</div>' + glance() + data() + sales() + service() + money_section() + customers() + action()
