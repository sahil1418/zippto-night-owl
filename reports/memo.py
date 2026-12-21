"""One-page CFO memo."""
from common import CITIES, CUSTOMERS, LIVE, REPO, M, ci, count, inr, money, num, pct, tab


def body():
    actions = {
        "Bengaluru": "Keep four night stores at ₹25",
        "Mumbai": "Four-week paid test, then three stores if under 37 orders per store-night",
        "Gurugram": "Cut from four night stores to two",
        "Hyderabad": "Cut from four night stores to two",
    }
    rows = [[c, count(M[f"density_{c}"]), money(M[f"actual_{c}"]), money(M[f"paid_{c}"]), money(M[f"plan_{c}"]), actions[c]] for c in CITIES]
    rows.append(["Total", "", money(M["night_total"]), money(M["paid_total"]), money(M["plan_total"]), ""])
    return f"""
<h1>End free night delivery, close four night stores, hold expansion</h1>
<p class="meta">To: Chief Financial Officer, Zippto &nbsp;·&nbsp; From: Sahil Kumar, Data Analyst &nbsp;·&nbsp; Eight weeks to 22 November 2026</p>

<p><b>Decision.</b> Charge ₹25 on every night order, run two night stores instead of four in Gurugram and in Hyderabad, and open no new city yet. Night delivery lost <b>{money(-M['night_total'])}</b> in eight weeks. The plan is modelled at about <b>{money(M['plan_total'], True)}</b> per eight weeks if those two cities lose a tenth of their orders, and {money(M['plan_stress'], True)} if they lose a fifth.</p>

<h2>Three pieces of evidence</h2>
<ol>
<li><b>The loss is store cost spread over too few orders.</b> A night order earns {inr(M['night_unit'])} after rider and packaging, then carries {inr(M['night_store_per_order'])} of store cost. The average night store needs {M['breakeven_orders']:.0f} orders and gets {M['orders_per_store_night']:.0f}. Gurugram and Hyderabad cause {M['small_city_loss_share']:.0f}% of the loss. Their customers order as often as anyone else, but each store has half as many customers behind it.</li>
<li><b>Free delivery costs more than it brings.</b> In the randomised test of {count(M['users_control'] + M['users_free'])} customers it raised night orders by {pct(M['lift'], 1)} (95% CI {ci(M['lift_lo'], M['lift_hi'], lambda v: pct(v, 1))}). It needed {M['breakeven_lift']:.0f}% to pay for itself. The offer cost <b>{money(-M['waiver_total'])}</b> (95% CI {ci(-M['waiver_total_hi'], -M['waiver_total_lo'], money)}), or {inr(M['cost_per_extra_order'], 0)} per extra order, and brought no detectable increase in customers.</li>
<li><b>Growth’s habit claim is not supported.</b> {M['repeat']:.0f}% of night buyers did come back, but steady night customers ordering at a fixed pace would show the same rate ({pct(M['no_habit_control'], 0)} expected and {pct(M['actual_repeat_control'], 0)} actual among paying customers). The offer’s lift fell from {M['w1_lift']:.0f}% in week 1 to {pct(M['nov_last2_lift'], 1)} in weeks 7 and 8, which cannot be told apart from zero.</li>
</ol>

<h2>City plan and money (eight-week night result)</h2>
{tab(["City", "Customers per store", "As run", "₹25, all stores", "Plan", "Action"], rows, right=(1, 2, 3, 4), hi=4, widths=["11%", "10%", "12%", "13%", "11%", "43%"])}
<p>Growth is right on one point: daytime orders did not fall, so night orders look additional. If nothing changes, expect about {count(M['fc_total'])} night orders and a {money(-M['fc_result'])} loss in the next four weeks.</p>

<h2>Risks</h2>
<ul>
<li><b>Lost orders.</b> The two-store plan stops paying if Gurugram loses more than {M['spare_Gurugram']:.0f}% of its orders or Hyderabad more than {M['spare_Hyderabad']:.0f}%. Closing both cities at night is worth almost as much ({money(M['closed_two_total'], True)}), so treat two stores as a trial.</li>
<li><b>Avoidable cost.</b> The savings assume the full ₹2,300 a night stops when a store closes. Rent or fixed salaries would not. The plan needs at least {M['plan_avoidable_needed']:.0f}% of it to stop.</li>
<li><b>Accounting.</b> If refunds are written off and discounts are fully Zippto-funded, the loss is {inr(-M['both_strict'])} per order, not {inr(-M['night_cm'])}.</li>
</ul>

<h2>Next steps</h2>
<ol>
<li><b>This week:</b> Finance confirms how much of the ₹2,300 stops at closure. Product sets the ₹25 fee for everyone and keeps the two test groups labelled, which turns the change into a habit test.</li>
<li><b>Next four weeks:</b> Operations picks the two stores to keep in each small city by delivery distance. Report paid orders per store-night, orders lost and on-time rate weekly.</li>
<li><b>After four weeks:</b> Close Gurugram or Hyderabad at night if volume is under {M['paid_breakeven_orders']:.0f} orders per store-night.</li>
</ol>
<p><b>What would change this advice.</b> Reopen expansion when all running cities cover store cost for four straight weeks at ₹25, and only where a store would serve about {CUSTOMERS} customers. Reconsider free delivery only if former free users keep ordering more after they start paying.</p>
<p class="note" style="margin:0">Evidence: <a href="{REPO}/blob/main/Night-Owl.pdf">full report</a> · <a href="{LIVE}">live dashboard</a> · <a href="{REPO}">code</a>. Plan figures are modelled from the experiment, not observed. The 10% loss is an assumption.</p>
"""
