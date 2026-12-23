"""Ask the Data: plain-English questions, answered by rules over published aggregates.

No language model is used here. A question becomes a small structured request, and every number in
the reply is computed from the same tables the charts use. interpreter.py can optionally ask a
model to reword a question these rules could not read; the calculation still happens here. A question that does not fit is
refused, with suggestions, instead of guessed at.
"""
import re
from dataclasses import dataclass, field

import pandas as pd

from . import language as nl
from .data import ARM_LABEL, CITIES, Selection, metrics, store_city, summarise, table
from nightowl.formatting import count, inr, money, pct
from nightowl.scenarios import simulate

SUGGESTED = [
    "Which city loses the most money at night?",
    "Compare Bengaluru and Mumbai night delivery profitability",
    "What happens if we charge ₹25 for all night deliveries?",
    "Did the promotion increase conversion?",
    "Which week had the highest treatment lift?",
    "What is the break-even order volume for Hyderabad?",
    "How much money did Zippto lose because of free delivery?",
    "Which stores should management investigate?",
    "Are customers developing a lasting night-ordering habit?",
    "How many night orders should we expect next month?",
]


@dataclass
class Context:
    """What the previous question settled, so 'and in Mumbai?' makes sense."""
    intent: str = ""
    metric: str = ""
    by: str = ""
    rank: str = ""
    sel: Selection = field(default_factory=Selection)
    fee: float = 25.0
    losing: bool = False


@dataclass
class Answer:
    text: str
    calc: str = ""
    source: str = ""
    scope: str = ""
    basis: str = "Observed"            # Observed / Experiment estimate / Modelled scenario / Forecast
    table: pd.DataFrame = None
    chart: dict = None                 # {"kind", "x", "y", "title"}
    ok: bool = True
    understood: bool = True            # False when the rules could not read the question at all


ALL_USERS = "All 42,000 assigned customers · eight weeks"


def _name(by, k):
    return {"arm": lambda: ARM_LABEL.get(k, k), "hr": lambda: f"{int(k):02d}:00", "week": lambda: f"Week {k}"}.get(by, lambda: str(k))()


def _source(met):
    return "cube, buyers" if met in ("repeat_pct", "buyers") else "cube"


def unsupported(reason=None):
    lead = f"The dataset has nothing on {reason}. " if reason else "I could not match that to anything in the published data, so I will not guess. "
    return Answer(lead + "Try one of these: " + "; ".join(f"“{s}”" for s in SUGGESTED[:3]) + ".", ok=False, understood=bool(reason))


# ------------------------------------------------------------------ metrics by slice
def _single(met, sel):
    m, r = nl.BY[met], summarise(sel).iloc[0]
    v = r[met]
    if not r.orders > 0:
        return Answer("There are no delivered orders in that selection.", scope=sel.label(), ok=False)
    if pd.isna(v):
        return Answer("Distinct buyers are not published for that combination of store and hours. Ask for one hour, or for the whole night.", scope=sel.label(), ok=False)
    extra = ""
    if met == "cm":
        extra = f", or {inr(r.cm_per_order)} per order across {count(r.orders)} orders"
    elif met == "cm_per_order":
        extra = f" across {count(r.orders)} orders, {money(r.cm)} in total"
    elif met == "on_time_pct" and sel.band.startswith("Night"):
        extra = f". The night promise is 15 minutes; on the 10-minute daytime promise it would be {pct(r.within_10_pct)}"
    return Answer(f"{m.label}: **{m.fmt(v)}**{extra}.", m.formula, _source(met), sel.label())


def _sliced(q, met, by, sel, rank):
    m, title = nl.BY[met], nl.DIMS[by][1]
    d = summarise(sel, by)
    d = d[(d.orders > 0) & d[met].notna()]
    if d.empty:
        return Answer("That breakdown is not published for this selection.", scope=sel.label(), ok=False)
    order = {"worst": m.low_is_bad, "best": not m.low_is_bad, "low": True, "high": False}.get(rank)
    if met in ("cm", "cm_per_order"):
        if re.search(r"\blos(e|es|ing|t|s|ses)\b|burn|bleed|negative|unprofitable", q) and rank != "low" or re.search(r"least profitable", q):
            order = True                       # "loses the most" means the most negative
        elif re.search(r"los(e|es|ing)", q) and rank == "low":
            order = False
    if order is None:
        shown = "; ".join(f"{_name(by, k)} **{m.fmt(v)}**" for k, v in d[met].head(8).items())
        text = f"{m.label} by {title.lower()}: {shown}" + ("; more in the table" if len(d) > 8 else "") + "."
    else:
        d = d.sort_values(met, ascending=order)
        lead = d.iloc[0]
        text = f"**{_name(by, d.index[0])}**: {m.label[0].lower() + m.label[1:] if m.label != 'GMV' else 'GMV'} of **{m.fmt(lead[met])}**"
        text += f" ({inr(lead.cm_per_order)} per order)" if met == "cm" else ""
        if len(d) > 1:
            text += f". Next is {_name(by, d.index[1])} at {m.fmt(d.iloc[1][met])}"
        if len(d) > 2:
            text += f"; the other end is {_name(by, d.index[-1])} at {m.fmt(d.iloc[-1][met])}"
        text += "."
    if by == "arm" and met in ("cm", "cm_per_order"):
        text += " Both groups share the store cost, so use the experiment page for the causal effect."
    cols = [met] + [c for c in ("orders", "cm_per_order") if c != met]
    t = d[cols].rename(columns={c: nl.BY[c].label for c in cols})
    t.insert(0, title, [_name(by, k) for k in d.index])
    return Answer(text, m.formula, _source(met), sel.label(), table=t.reset_index(drop=True),
                  chart=dict(kind="line" if by == "week" and order is None else "bar", x=title, y=m.label, title=f"{m.label} by {title.lower()}"))


def _compare(sel, names):
    d = summarise(sel, "city").reindex(names).dropna(subset=["orders"])
    if len(d) < 2:
        return Answer("One side of that comparison has no orders.", ok=False)
    best, worst = d.cm_per_order.idxmax(), d.cm_per_order.idxmin()
    hi, lo = d.cm_per_order[best], d.cm_per_order[worst]
    text = f"**{best}** has the stronger margin: {inr(hi)} per order against {inr(lo)} in {worst}, a gap of {inr(hi - lo)}."
    if sel.band.startswith("Night") and not sel.arms and not sel.hours:
        nights = (sel.weeks[1] - sel.weeks[0] + 1) * 7 * 4
        need = table("econ_breakeven").set_index("city").breakeven_orders["All cities"]
        text += (f" Before store cost the orders earn {inr(d.unit_margin[best])} and {inr(d.unit_margin[worst])}. The rest is density: "
                 f"{d.orders[best] / nights:.1f} orders per store-night in {best}, {d.orders[worst] / nights:.1f} in {worst}, against about {need:.0f} needed.")
    f = {k: nl.BY[k].fmt for k in ("orders", "gmv", "aov", "unit_margin")} | {"store_per_order": inr} | {
        k: nl.BY[k].fmt for k in ("cm_per_order", "cm", "on_time_pct", "refund_pct", "repeat_pct")}
    lab = {k: "Store cost per order" if k == "store_per_order" else nl.BY[k].label for k in f}
    t = pd.DataFrame({"Measure": [lab[k] for k in f], **{n: [f[k](d.loc[n, k]) for k in f] for n in d.index}})
    return Answer(text, "every measure rebuilt from sums within the selection", "cube, buyers, econ_breakeven", sel.label(), table=t)


def _night_day(met, sel):
    m = nl.BY[met]
    n, d = (summarise(sel.but(band=b)).iloc[0] for b in ("Night 00-04", "Day 04-24"))
    text = f"{m.label}: **{m.fmt(n[met])}** at night and **{m.fmt(d[met])}** by day."
    if met == "on_time_pct":
        text += f" The promises differ: 15 minutes at night, 10 by day. On a common 10-minute promise it is {pct(n.within_10_pct)} against {pct(d.within_10_pct)}."
    t = {"Band": ["Night", "Day"], m.label: [n[met], d[met]], "Orders": [n.orders, d.orders]}
    return Answer(text, m.formula, _source(met), sel.but(band="All hours").label(), table=pd.DataFrame(t))


# ------------------------------------------------------------------ scenarios
def _fee(sel, fee):
    if fee > 60:
        return Answer(f"₹{fee:g} is far outside the tested range of ₹0 to ₹25, so any number would be invented. Try a fee up to ₹50.", ok=False)
    M, inp = metrics(), table("scenario_inputs")
    now, act = simulate(inp, fee=fee), inp.set_index("city")
    if sel.cities:
        now, act = now[now.city.isin(sel.cities)], act.loc[list(sel.cities)]
    where = " and ".join(sel.cities) or "all four cities"
    r, a, o, ao = now.result.sum(), act.actual_result.sum(), now.orders.sum(), act.actual_orders.sum()
    text = (f"With a ₹{fee:g} fee on every night order in {where}, the eight-week night result would be about **{money(r)}** instead of the actual {money(a)}, "
            f"a change of **{money(r - a, True)}**. Orders would be about {count(o)}, {abs(100 * (o / ao - 1)):.1f}% {'fewer' if o < ao else 'more'}.")
    if fee == 25 and not sel.cities:
        text += " It would still lose money because Gurugram and Hyderabad are too thin for four stores each."
    if fee > 25:
        text += " **Caution:** the experiment tested only ₹0 and ₹25. Above ₹25 this is a straight-line extrapolation and needs its own test."
    t = now[["city", "orders", "unit_margin", "result"]].assign(orders=lambda d: d.orders.round())
    t.columns = ["City", "Orders", "Contribution per order before store cost", "Night result"]
    return Answer(text, f"paid orders per user × users × (1 + {M['lift']:.2f}% × (25 − fee) ÷ 25) × (goods margin + fee − ₹58 − ₹7) − ₹2,300 × store-nights",
                  "scenario_inputs", f"{where} · eight weeks · all stores open", "Modelled scenario", t.reset_index(drop=True),
                  dict(kind="bar", x="City", y="Night result", title=f"Night result at a ₹{fee:g} fee"))


def _consolidate(q, sel, fee):
    inp = table("scenario_inputs")
    whole = re.search(r"everywhere|everything|night (delivery|service|shift)", q)
    pick = list(sel.cities) or (list(CITIES) if whole else ["Gurugram", "Hyderabad"])
    m = re.search(r"\b(one|two|three|half|1|2|3)\b (?:of the |of its )?(?:night |dark )?stores?", q)
    word = m[1] if m else ""
    k = 2 if word in ("", "half") else int(word) if word.isdigit() else nl.WORDS[word]
    if re.search(r"(clos|shut|remov|cut)\w* (one|three|1|3)\b", q):
        k = 4 - k
    closing = not m and re.search(r"\b(clos|shut|stop|exit|end|kill)", q)

    def result(stores, loss):
        s = simulate(inp, fee=fee, stores={c: stores for c in pick}, leakage={c: loss for c in pick})
        return s.set_index("city").loc[pick]
    base, names = result(4, 0), " and ".join(pick)
    before = base.result.sum()
    if closing:
        return Answer(f"Closing night service in {names} would remove a modelled result of **{money(before)}** per eight weeks at a ₹{fee:g} fee, if the ₹2,300 per store-night really stops. "
                      f"It also gives up about {count(base.orders.sum())} night orders.", "paid result with four stores, removed", "scenario_inputs", f"{names} · eight weeks", "Modelled scenario")
    out = pd.DataFrame([{"Orders lost": f"{100 * x:.0f}%", "Night result": result(k, x).result.sum(), "Change against four stores": result(k, x).result.sum() - before}
                        for x in (0, .1, .2, .3)])
    s = result(k, 0)
    text = (f"Running **{k} night store{'s' if k > 1 else ''}** per city instead of four in {names}, at a ₹{fee:g} fee, moves the eight-week result from {money(before)} to "
            f"**{money(out['Night result'][1])}** if 10% of orders are lost, or {money(out['Night result'][0])} if none are.")
    if s.spare_demand.min() > 0:
        text += f" It stays above zero up to {100 * s.spare_demand.min():.0f}% lost" + (f" in {s.spare_demand.idxmin()}, the tighter city." if len(pick) > 1 else ".")
    text += f" Load would be up to {s.orders_per_store_night.max():.0f} orders per store-night; the busiest store today averages {table('econ_stores').orders_per_night.max():.0f}."
    return Answer(text, "scenario model with fewer store-nights; the share of orders lost is an assumption, not a measurement", "scenario_inputs, econ_stores",
                  f"{names} · eight weeks", "Modelled scenario", out)


def _breakeven(sel):
    b, paid = table("econ_breakeven").set_index("city"), simulate(table("scenario_inputs")).set_index("city")
    names = list(sel.cities) or CITIES
    if len(names) == 1:
        c, r = names[0], b.loc[names[0]]
        text = (f"{c} needs about **{r.breakeven_orders:.0f} orders per store-night** to cover ₹2,300, and it averages {r.orders_per_store_night:.1f}. "
                f"Each order contributes {inr(r.contribution_per_order)} before store cost. If everyone paid ₹25 the bar would drop to {paid.breakeven_orders[c]:.0f}. "
                f"With demand unchanged, it would take an average fee of {inr(r.breakeven_fee, 0)} or an average basket of {inr(r.breakeven_aov, 0)} to break even.")
    else:
        text = "Orders needed per store-night to cover ₹2,300, against what each city gets: " + "; ".join(
            f"{n} **{b.breakeven_orders[n]:.0f}** needed, {b.orders_per_store_night[n]:.1f} actual" for n in names) + "."
    t = b.loc[names, ["orders_per_store_night", "breakeven_orders", "contribution_per_order", "breakeven_fee", "breakeven_aov"]].reset_index()
    t.columns = ["City", "Orders per store-night", "Break-even orders", "Contribution per order before store cost", "Break-even fee", "Break-even basket"]
    return Answer(text, "₹2,300 ÷ contribution per order before store cost", "econ_breakeven, scenario_inputs", "Night · all 8 weeks · both groups as run", table=t)


# ------------------------------------------------------------------ experiment
def _conversion():
    r = table("exp_effects").set_index("key").loc["conversion"]
    return Answer(f"**No clear increase.** {r.control:.2f}% of paid customers and {r.treatment:.2f}% of free-delivery customers placed a night order: {pct(r['diff'], 2, True)[:-1]} points, "
                  f"95% CI {pct(r.lo)[:-1]} to {pct(r.hi)[:-1]}, p = {r.p:.2f}. The offer made existing night buyers order more often; it did not bring in measurably more of them.",
                  "two-proportion comparison with every assigned customer in the denominator", "exp_effects", ALL_USERS, "Experiment estimate")


def _waiver_cost():
    M = metrics()
    back = 100 * (1 + M["waiver_total"] / M["waiver_fees"])
    return Answer(f"**About {money(-M['waiver_total'])}** in eight weeks (95% CI {money(-M['waiver_total_hi'])} to {money(-M['waiver_total_lo'])}). The offer gave up {money(M['waiver_fees'])} in fees and the extra orders "
                  f"earned back about {back:.0f}% of that. It works out to {inr(-M['waiver_cm'])} per treated customer, or {inr(M['cost_per_extra_order'], 0)} for each extra order. "
                  f"To pay for itself the offer needed {M['breakeven_lift']:.0f}% more orders; it got {M['lift']:.1f}%.",
                  f"difference in night contribution per assigned customer × {count(M['users_free'])} treated customers", "exp_effects", ALL_USERS, "Experiment estimate")


def _novelty(sel, rank):
    M, w = metrics(), table("exp_weekly").set_index("week")

    def line(k):
        r = w.loc[k]
        return f"**{pct(100 * r.lift, 1, True)}** (95% CI {pct(100 * r.lo, 1)} to {pct(100 * r.hi, 1)})"
    if sel.weeks[0] == sel.weeks[1]:
        text = f"In week {sel.weeks[0]} the lift was {line(sel.weeks[0])}."
    elif rank:
        low = rank in ("low", "worst")
        k = w.lift.idxmin() if low else w.lift.idxmax()
        text = f"**Week {k}** had the {'lowest' if low else 'highest'} lift: {line(k)}."
    else:
        text = "**The effect faded by about two thirds.**"
    text += (f" Weeks 1 to 4 averaged {pct(M['nov_early_lift'], 1, True)}, weeks 5 to 8 {pct(M['nov_late_lift'], 1, True)}, and the last two weeks {pct(M['nov_last2_lift'], 1, True)}, "
             "which cannot be told apart from zero.")
    t = pd.DataFrame({"Week": [f"Week {i}" for i in w.index], "Lift %": 100 * w.lift, "95% low": 100 * w.lo, "95% high": 100 * w.hi}).reset_index(drop=True)
    return Answer(text, "free ÷ paid night orders per assigned customer − 1", "exp_weekly, metrics", ALL_USERS, "Experiment estimate", t,
                  dict(kind="lift", x="Week", y="Lift %", title="Order lift by week"))


def _lift(sel):
    if sel.cities:
        c = table("exp_city").set_index("city").loc[list(sel.cities)]
        text = "Order lift from free delivery: " + "; ".join(f"{n} **{pct(100 * r.lift, 1, True)}** (95% CI {pct(100 * r.lift_lo, 1)} to {pct(100 * r.lift_hi, 1)})" for n, r in c.iterrows())
        return Answer(text + f". Differences between cities are no larger than chance would give (p = {c.heterogeneity_p.iloc[0]:.2f}).", "same comparison within the city", "exp_city",
                      ", ".join(sel.cities) + " · eight weeks", "Experiment estimate")
    M, r = metrics(), table("exp_effects").set_index("key").loc["orders_user"]
    return Answer(f"**It raised orders and lost money.** Night orders per assigned customer rose from {r.control:.3f} to {r.treatment:.3f}: **{pct(M['lift'], 2, True)}** "
                  f"(95% CI {M['lift_lo']:.1f}% to {M['lift_hi']:.1f}%, p < 0.001). Contribution before store cost fell by {inr(-M['waiver_cm'])} per customer, conversion did not move, "
                  f"and the lift shrank from {M['w1_lift']:.0f}% in week 1 to about zero in week 8.", "intention to treat, customer as the unit", "exp_effects, exp_weekly", ALL_USERS, "Experiment estimate")


def _randomisation():
    M, b = metrics(), table("exp_balance")
    t = b[["check", "control", "treatment", "p"]].rename(columns={"check": "Check", "control": "Paid", "treatment": "Free", "p": "p-value"})
    return Answer(f"**The groups look comparable.** The split is {count(M['users_control'])} paid to {count(M['users_free'])} free (p = {M['srm_p']:.2f} for 50:50). Pre-launch orders, GMV and city mix match. "
                  f"One wrinkle is account age: treated accounts are 3 days newer, a standardised difference of {abs(M['tenure_smd']):.3f} against the usual 0.1 concern level. "
                  "Adjusting for it leaves the results unchanged.", "chi-square, Welch and joint F tests on pre-launch data", "exp_balance, exp_robustness", ALL_USERS, "Experiment estimate", t)


# ------------------------------------------------------------------ narrative findings
def _habit():
    M = metrics()
    t = table("habit_gaps").pivot(index="order_number", columns="arm", values="within_28").mul(100).round(1).reset_index()
    t.columns = ["After order number", "Paid: ordered again within 28 days %", "Free: ordered again within 28 days %"]
    t["After order number"] = [str(v) if v < 5 else "5 or later" for v in t["After order number"]]
    return Answer(f"**The data does not show one.** {M['repeat']:.1f}% of night buyers came back, but a fixed group of night customers ordering at a constant rate would look the same: "
                  f"that no-habit benchmark is {M['no_habit_control']:.1f}% for paid customers and the actual figure is {M['actual_repeat_control']:.1f}%. A habit should also make each order raise the chance of the next, "
                  "and that chance is flat from the first order to the fifth. Proving a habit needs a test that removes the offer and keeps watching both groups.",
                  "zero-truncated Poisson benchmark; reorder odds with 28 days of follow-up", "habit_benchmark, habit_gaps", "All night buyers · eight weeks", table=t)


def _daytime():
    M, d = metrics(), table("daytime")
    t = d[["method", "estimate", "lo", "hi", "unit"]].round(4)
    t.columns = ["Method", "Estimate", "95% low", "95% high", "Unit"]
    return Answer(f"**No sign that night orders replace day orders, and no daytime bonus either.** On dates when buyers ordered at night they were just as likely to order by day, and total daytime volume did not dip after launch. "
                  f"In the randomised comparison free delivery changed day orders by {M['day_waiver']:+.3f} per customer (95% CI −{abs(M['day_waiver_lo']):.3f} to {M['day_waiver_hi']:.3f}). "
                  f"At the pessimistic end of the before-and-after comparison, {M['displaced_worst']:.1f}% of night orders displaced a day order.",
                  "several methods with different weaknesses", "daytime", "All customers · before and after launch", "Observed", t)


def _stores(sel):
    s = table("econ_stores")
    s = s[s.city.isin(sel.cities)] if sel.cities else s
    w = s.iloc[0]
    if sel.cities:
        text = f"In {', '.join(sel.cities)}, start with **{w.store_id}**: {money(w.result)} on {w.orders_per_night:.1f} orders a night, covering its cost on {w.nights_covering_cost_pct:.0f}% of nights."
    else:
        thin = s[s.city.isin(["Gurugram", "Hyderabad"])]
        good = s[s.result > 0]
        text = (f"**All {len(thin)} night stores in Gurugram and Hyderabad.** Each lost {money(-thin.result.max())} to {money(-thin.result.min())} on {thin.orders_per_night.min():.0f} to {thin.orders_per_night.max():.0f} orders a night, "
                f"about half of break-even. The largest loss is {w.store_id} ({money(w.result)}). They look alike, so the remedy is fewer stores, not a problem at one of them. "
                f"Only {', '.join(good.store_id)} made money.")
    t = s[["store_id", "city", "orders_per_night", "result", "cm_per_order", "nights_covering_cost_pct"]].reset_index(drop=True)
    t.columns = ["Store", "City", "Orders per night", "Night result", "Contribution per order", "Nights covering cost %"]
    return Answer(text, "contribution before store cost − ₹2,300 × 56 nights", "econ_stores", "Night · all 8 weeks", table=t, chart=dict(kind="bar", x="Store", y="Night result", title="Night result by store"))


def _late(sel):
    n = sel.cities[0] if len(sel.cities) == 1 else "All cities"
    r = table("econ_late_hours").set_index("city").loc[n]
    return Answer(f"It depends on what the shorter shift saves. In {'all four cities' if n == 'All cities' else n}, orders after 02:00 earn **{inr(r.cm_per_store_night, 0)} per store-night** before store cost. "
                  f"Closing at 02:00 pays only if it cuts the ₹2,300 store cost by more than {r.saving_needed_pct:.0f}%. The cost sheet does not say how much of that cost varies with hours.",
                  "contribution from 02:00 to 03:59 ÷ store-nights", "econ_late_hours", f"{n} · all 8 weeks")


def _forecast(sel):
    M = metrics()
    if sel.cities:
        c = table("fc_city").set_index("city").loc[list(sel.cities)]
        text = "Next four weeks under the current policy: " + "; ".join(f"{n} **{count(r.orders)}** night orders (95% range {count(r.lo95)} to {count(r.hi95)})" for n, r in c.iterrows()) + "."
    else:
        text = (f"**About {count(M['fc_total'])} night orders** in the four weeks from 23 November if the current policy continues (95% range {count(M['fc_lo'])} to {count(M['fc_hi'])}), and a night result near "
                f"{money(M['fc_result'])}. Charging everyone ₹25 would mean about {count(M['fc_paid_orders'])} orders and {money(M['fc_paid_result'])}.")
    f = table("fc_weekly")[["period", "orders", "lo95", "hi95"]].round()
    f.columns = ["All cities, period", "Orders", "95% low", "95% high"]
    return Answer(text, "average of the last 7 days, the best of ten methods in a rolling back-test", "fc_weekly, fc_city, fc_backtest", "Four weeks from 23 Nov · current half-free policy", "Forecast", f)


def _recommend(q):
    M = metrics()
    lead = "**Not yet.** Expanding now would copy a loss. First: " if "expan" in q else "**Both are partly right.** " if "right" in q else ""
    return Answer(f"{lead}**End free night delivery and run fewer stores in the two thinnest cities.** (1) Charge ₹25 to everyone, worth about {money(M['paid_gain'])} per eight weeks. (2) Keep Bengaluru, which turns positive at ₹25. "
                  f"(3) Give Mumbai a four-week paid test; it sits close to zero. (4) In Gurugram and Hyderabad run two night stores instead of four, and close if paid volume stays below {M['paid_breakeven_orders']:.0f} orders per store-night. "
                  f"Together these move the night result from {money(M['night_total'])} to about {money(M['plan_total'], True)}, assuming a tenth of orders in those two cities are lost. Do not expand before that holds, and then only where a store would have about {count(round(M['customers_needed'], -2))} customers behind it. "
                  "The CFO is right about the loss. Growth is right that the demand is real, but free delivery did not build it.",
                  "experiment effect plus scenario model", "scenario_ladder, exp_effects", "Eight weeks", "Modelled scenario")


def _quality(q):
    M, t = metrics(), table("dq_audit")
    hit = next((t[t.issue.str.contains(k)] for w, k in [("duplicat", "Duplicate"), (r"utc|timestamp", "Mixed UTC"), ("test order", "Test orders"), ("cancel", "Cancelled")] if re.search(w, q)), None)
    if hit is None:
        text = (f"Cleaning took {count(M['raw_rows'])} raw rows to **{count(M['delivered'])}** delivered orders. The biggest risk was time zones: reading UTC as IST would have cut the night share from "
                f"{M['night_share']:.1f}% to {M['dq_share_utc']:.1f}%.")
    elif len(hit) > 1:
        text = f"**{count(M['dup_rows'])}** duplicate rows were removed: {count(hit.rows_affected.iloc[0])} exact copies and {count(hit.rows_affected.iloc[1])} that matched only after times and city names were normalised."
    else:
        r = hit.iloc[0]
        text = f"{r.issue}: **{count(r.rows_affected)}** rows. {r.resolution}. {r.impact}."
    return Answer(text, "issue log on the Data & method page", "dq_audit, dq_funnel", "All 16 weeks", table=table("dq_funnel").rename(columns=dict(step="Step", rows="Rows", removed="Removed")))


def _why():
    M = metrics()
    return Answer(f"**Store cost is spread over too few orders.** A night order earns {inr(M['night_unit'])} after rider and packaging but carries {inr(M['night_store_per_order'])} of store cost. Stores average "
                  f"{M['orders_per_store_night']:.0f} orders a night and need {M['breakeven_orders']:.0f}. Gurugram and Hyderabad get about 23 and cause {M['small_city_loss_share']:.0f}% of the loss. "
                  "Free delivery adds to it by removing ₹25 from half the orders.", "contribution ledger per order", "econ_band, econ_breakeven", "Night · all 8 weeks")


def _city_reason(city):
    """Why one city loses money, from the published eight-week tables."""
    M, b, d = metrics(), table("econ_breakeven").set_index("city").loc[city], table("econ_density").set_index("city").customers_per_store
    text = f"Over all eight weeks its stores average {b.orders_per_store_night:.0f} orders a night and need {b.breakeven_orders:.0f} to cover store cost. "
    if city in ("Gurugram", "Hyderabad"):
        return text + f"The main reason is customers: {count(d[city])} per store against {count(d['Bengaluru'])} in Bengaluru, although each customer orders about as often."
    return text + f"Free delivery is part of the gap: with ₹25 for everyone its modelled result is {money(M[f'paid_{city}'])}, against {money(M[f'actual_{city}'])} as run."


def _why_city(cities):
    return Answer(" ".join(f"**Why {c} loses money.** {_city_reason(c)}" for c in cities), "contribution ledger; customers ÷ night stores", "econ_breakeven, econ_density, metrics", "Night · all 8 weeks")


def _definition(q):
    m = nl.metric(q)
    if re.search(r"\bnight\b", q) and m in ("", "orders"):
        return Answer("**Night** means orders placed from 00:00 up to but not including 04:00 IST. Everything else is day.", "", "questions.md")
    if m:
        return Answer(f"**{nl.BY[m].label}** = {nl.BY[m].formula}.", nl.BY[m].formula, "Definitions on the Data & method page")
    return unsupported()


def _help():
    return Answer("Ask about orders, GMV, basket size, margin, repeat, refunds or on-time by city, store, hour, week or group. You can also ask about the free-delivery experiment, break-even, fee and store "
                  "scenarios, or the forecast. Follow-ups such as “and in Mumbai?” work too.")


# ------------------------------------------------------------------ entry point
FOLLOW = re.compile(r"(and|what about|how about|same|now|only|just|but|ok|then|also|or|by|for|in)\b")


def ask(question, ctx=None):
    """Return (Answer, Context). The context carries filters into follow-up questions."""
    prev = ctx or Context()
    if not question or not question.strip():
        return unsupported(), prev
    q = nl.clean(question[:400])
    for rx, what in nl.OUT_OF_DATA:
        if re.search(rx, q):
            return unsupported(what), prev
    m = re.search(nl.ELSEWHERE, q)
    if place := m[1].title() if m else nl.unknown_place(question[:400]):
        return unsupported(f"{place}; it covers Bengaluru, Mumbai, Gurugram and Hyderabad"), prev
    if re.search(r"\b(august|july|june|2025|before launch|pre-launch)\b", q):
        return unsupported("the weeks before launch in this view; it starts on 28 September 2026"), prev

    if re.search(r"\b(drop|delete|insert|update|alter|create|truncate)\b.*\b(table|from|into|set)\b|\bselect\b.*\bfrom\b|;\s*--", question.lower()):
        return Answer("I answer questions in plain English and do not run SQL. The twelve official queries are in ANSWERS.md.", ok=False), prev

    intent, met, dims, rank, fee = nl.intent(q), nl.metric(q), nl.dims(q), nl.rank(q), nl.fee(q)
    cities, weeks, hours, arms, band = nl.cities(q), nl.weeks(q), nl.hours(q), nl.arms(q), nl.band(q)
    store = next((s for s in store_city() if s.lower() in q), "")
    follow = bool(prev.intent) and (bool(FOLLOW.match(q)) or len(q.split()) <= 4)
    if not any([intent, met, dims, cities, weeks, hours, arms, store, band, fee is not None and follow]):
        return unsupported(), prev
    if not follow and not any([intent, met, dims, cities, store]):
        return unsupported(), prev
    if hours and all(h in (4, 5) for h in hours):
        return Answer("Zippto has no orders between 04:00 and 05:59.", ok=False), prev

    if follow and not intent and (not met or met == prev.metric):
        intent, met = ("" if prev.intent == "metric" else prev.intent), met or prev.metric
        if not dims and prev.by and not store and not (prev.by == "city" and cities) and not weeks:
            dims = [prev.by]
        elif not dims and prev.by and weeks and prev.by != "week":
            dims = [prev.by]
        rank = rank or (prev.rank if dims else "")
        if prev.losing and rank == prev.rank:
            q += " losing"                    # keep "loses the most" pointing at the most negative
    base = prev.sel if follow else Selection()
    both = band == "both" and not hours
    sel = Selection(cities=() if store else cities or base.cities, band=band if band and band != "both" else base.band, weeks=weeks or base.weeks,
                    arms=arms or base.arms, store=store or ("" if cities else base.store), hours=hours or (() if band else base.hours))
    if sel.hours:
        sel = sel.but(band="All hours")
    # A breakdown request ("why" or "repeat" with a dimension) is a metric question, not a narrative.
    if (intent == "why" and met and dims and re.search(r"\bby\b", q)) or (intent == "stores" and store) or (intent == "habit" and met == "repeat_pct" and not re.search(r"habit|lasting|loyal", q)):
        intent = ""

    if intent == "why" and not cities and re.search(r"\bwhich city\b", q) and met in ("", None, "cm", "cm_per_order"):
        intent = ""                            # name the city first; the reason is added to that answer

    new = Context(intent or "metric", met, "", rank, sel, prev.fee, bool(re.search(r"\blos(e|es|ing)\b", q)))
    if intent == "fee":
        restore = re.search(r"(remov|stop|end|drop|scrap|cancel)\w*.*(free|waiver|promo)|restor", q)
        free = re.search(r"free (delivery )?for (everyone|all)|make .*free|free.*(everyone|all)|(remov|drop|scrap|cancel)\w* .*fee", q)
        new.fee = fee if fee is not None else 25.0 if restore else 0.0 if free else prev.fee if follow else 25.0
        return _fee(sel, new.fee), new
    if intent == "consolidate":
        return _consolidate(q, sel, fee if fee is not None else 25.0), new
    if intent == "novelty" or (intent == "lift" and (weeks or "week" in dims)):
        new.intent = "novelty"
        return _novelty(sel, rank), new
    direct = {"breakeven": lambda: _breakeven(sel), "conversion": _conversion, "waiver_cost": _waiver_cost, "lift": lambda: _lift(sel), "randomisation": _randomisation, "habit": _habit,
              "daytime": _daytime, "stores": lambda: _stores(sel), "late": lambda: _late(sel), "forecast": lambda: _forecast(sel), "recommend": lambda: _recommend(q), "quality": lambda: _quality(q),
              "why": _why, "definition": lambda: _definition(q), "help": _help}
    if intent == "why" and sel.cities and cities and not store and band != "Day 04-24" and met in ("", None, "cm", "cm_per_order"):
        return _why_city(sel.cities), new
    if intent in direct:
        return direct[intent](), new

    if not met:
        met = "cm_per_order" if re.search(r"compar|versus|\bvs\b|perform|doing|better", q) else "cm"
    new.metric = met
    if len(sel.cities) >= 2 and cities and (not dims or dims == ["city"]):
        new.by = "city"
        return _compare(sel, list(sel.cities)), new
    if both:
        return _night_day(met, sel), new
    skip = {"week" if weeks else "", "arm" if arms else "", "store_id" if store or (met == "store_cost" and not re.search(r"by store|which store", q)) else ""}
    if len(sel.cities) == 1 and not re.search(r"cities|by city|which city", q):
        skip.add("city")
    if "city" in dims and re.search(r"which city|by city", q):
        dims = ["city"]
    by = next((d for d in dims if d not in skip), "")
    if by == "arm":
        sel = sel.but(arms=())
    if by == "city":
        sel = sel.but(store="")
    new.by, new.sel = by, sel
    if not by:
        return _single(met, sel), new
    a = _sliced(q, met, by, sel, rank)
    if by == "city" and met in ("cm", "cm_per_order") and new.losing and rank != "low" and re.search(r"\bwhy\b|\breason", q) and sel == Selection(cities=sel.cities) and a.table is not None:
        a.text += f" **Why:** {_city_reason(a.table.iloc[0, 0])}"
    return a, new
