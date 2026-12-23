"""Night-shift scenario model. Pure pandas, so the dashboard and the report run the same code.

Baseline: the paid (control) arm's behaviour scaled to every customer in the city.
Fee response: the experiment priced delivery at ₹0 and ₹25 only. The model draws a straight
line through those two points; any fee above ₹25 is therefore an extrapolation.
"""
import pandas as pd

from .config import NIGHTS, PAID_FEE


def simulate(inputs, fee=25.0, stores=None, leakage=None, demand=0.0, aov=0.0, rider=58.0,
             packaging=7.0, store_cost=2300.0, avoidable=1.0, lift=None, nights=NIGHTS):
    """Night result by city.

    stores     night stores to run per city, e.g. {"Hyderabad": 2}; default keeps all four
    leakage    share of a city's night orders lost when stores close, e.g. {"Hyderabad": .1}
    demand     additional demand change (0.10 = +10%), applied after the fee response
    avoidable  share of a closed store's night cost that actually stops
    lift       demand uplift of ₹0 versus ₹25; default is the eight-week estimate
    """
    stores, leakage = stores or {}, leakage or {}
    rows = []
    for r in inputs.itertuples():
        up = r.lift if lift is None else lift
        response = max(0.0, 1 + up * (PAID_FEE - fee) / PAID_FEE)
        open_ = stores.get(r.city, r.night_stores)
        orders = (r.paid_orders_per_user * r.users * response * (1 + demand)
                  * (1 - leakage.get(r.city, 0.0)) * nights / NIGHTS)
        unit = r.paid_goods_margin * (1 + aov) + fee - rider - packaging
        fixed = store_cost * nights * (open_ + (r.night_stores - open_) * (1 - avoidable))
        contribution = orders * unit
        rows.append(dict(city=r.city, stores=open_, orders=orders, unit_margin=unit, contribution=contribution,
                         store_cost=fixed, result=contribution - fixed,
                         orders_per_store_night=orders / nights / open_ if open_ else 0.0,
                         breakeven_orders=fixed / nights / open_ / unit if unit > 0 and open_ else float("nan"),
                         spare_demand=1 - fixed / contribution if contribution > 0 else float("nan")))
    return pd.DataFrame(rows)


# The recommended plan. The 10% leakage is an assumption, not a measurement.
PLAN_STORES = {"Gurugram": 2, "Hyderabad": 2}
PLAN_LEAKAGE = {"Gurugram": .10, "Hyderabad": .10}


def plan_risk(inputs, lost=(0, .05, .10, .15, .20), stops=(1.0, .9, .8, .7)):
    """The plan when stores lose orders and part of their cost does not stop, both at once.

    The ranges are chosen for illustration; the data measures neither. `needed` columns give the share
    of a closed store's cost that must stop for the plan to earn a profit, or to beat keeping four stores.
    """
    keep_four = simulate(inputs).result.sum()
    rows = []
    for x in lost:
        run = lambda a: simulate(inputs, stores=PLAN_STORES, leakage={c: x for c in PLAN_STORES}, avoidable=a).result.sum()
        best, saving = run(1.0), run(1.0) - run(0.0)
        for a in stops:
            shut = simulate(inputs, stores={c: 0 for c in PLAN_STORES}, leakage={c: 1.0 for c in PLAN_STORES}, avoidable=a).result.sum()
            rows.append(dict(orders_lost=x, cost_stops=a, result=run(a), four_stores=keep_four, both_closed=shut,
                             needed_for_profit=1 - best / saving, needed_to_beat_four=1 - (best - keep_four) / saving))
    return pd.DataFrame(rows)
