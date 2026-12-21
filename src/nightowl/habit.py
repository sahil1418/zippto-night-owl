"""Does the repeat rate show a habit, or only that some people order often?"""
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import poisson
from statsmodels.duration.survfunc import SurvfuncRight, survdiff

from .config import LAUNCH, NIGHTS


def poisson_benchmark(x):
    """What repeat rate would a customer with NO habit produce?

    Fit a zero-truncated Poisson to buyers in each arm: a fixed group of night customers who
    order at a constant average rate, where one order never makes the next more likely.
    """
    rows, dist = [], []
    for t, arm in [(0, "control"), (1, "free_delivery")]:
        n = x.n[x.t == t]
        b = n[n > 0]
        lam = brentq(lambda v: v / (1 - np.exp(-v)) - b.mean(), .01, 30)
        p0 = np.exp(-lam)
        rows.append(dict(arm=arm, buyers=len(b), orders_per_buyer=b.mean(), rate=lam, actual_repeat=(b >= 2).mean(),
                         no_habit_repeat=1 - lam * p0 / (1 - p0), night_segment=(n > 0).mean() / (1 - p0),
                         variance_ratio=b.var() / (b.mean() * (1 + lam - b.mean()))))
        for k in range(1, 11):
            top = k == 10
            dist.append(dict(arm=arm, orders=k, actual=((b >= k) if top else (b == k)).mean(),
                             expected=(poisson.sf(k - 1, lam) if top else poisson.pmf(k, lam)) / (1 - p0)))
    return pd.DataFrame(rows), pd.DataFrame(dist)


def cohorts(x):
    """Share of each first-order-week cohort that orders in each later week."""
    w = x[[f"w{i}" for i in range(1, 9)]].to_numpy()
    first = np.where(w.any(axis=1), (w > 0).argmax(axis=1) + 1, 0)
    rows = []
    for t, arm in [(0, "control"), (1, "free_delivery")]:
        for c in range(1, 9):
            m = (first == c) & (x.t == t).to_numpy()
            for k in range(c, 9):
                rows.append(dict(arm=arm, cohort=c, week=k, age=k - c, buyers=int(m.sum()), active=(w[m, k - 1] > 0).mean(),
                                 orders=w[m, k - 1].mean()))
    return pd.DataFrame(rows)


def second_order(db):
    """Kaplan-Meier time from first to second night order. Buyers with no second order are censored on 22 Nov."""
    g = db.sql("""
      WITH s AS (SELECT customer_id, arm, ist, row_number() OVER (PARTITION BY customer_id ORDER BY ist) k FROM post WHERE band = 'Night')
      SELECT a.arm, a.ist AS first, b.ist AS second FROM s a LEFT JOIN s b ON a.customer_id = b.customer_id AND b.k = 2 WHERE a.k = 1
    """).df()
    end = pd.Timestamp(LAUNCH) + pd.Timedelta(days=NIGHTS)
    g["event"] = g.second.notna().astype(int)
    g["days"] = ((g.second.fillna(end) - g["first"]).dt.total_seconds() / 86400).clip(lower=1e-6)
    rows, summary = [], {}
    for arm, s in g.groupby("arm"):
        km = SurvfuncRight(s.days, s.event)
        for d in range(0, 50):
            i = np.searchsorted(km.surv_times, d, side="right") - 1
            rows.append(dict(arm=arm, day=d, reordered=1 - km.surv_prob[i] if i >= 0 else 0.0))
        summary[f"median_days_{arm}"] = float(km.quantile(.5))
    summary["logrank_p"] = float(survdiff(g.days, g.event, g.arm)[1])
    return pd.DataFrame(rows), summary


def gaps(db):
    """Gap to the next order by order number, restricted to orders with 28 days of follow-up left."""
    return db.sql("""
      WITH s AS (SELECT customer_id, arm, ist, row_number() OVER w k, lead(ist) OVER w nxt
                 FROM post WHERE band = 'Night' WINDOW w AS (PARTITION BY customer_id ORDER BY ist))
      SELECT arm, least(k, 5) AS order_number, count(*) n,
             avg((nxt IS NOT NULL AND nxt < ist + INTERVAL 7 DAY)::INT)  AS within_7,
             avg((nxt IS NOT NULL AND nxt < ist + INTERVAL 28 DAY)::INT) AS within_28
      FROM s WHERE ist < TIMESTAMP '2026-10-26' GROUP BY ALL ORDER BY ALL
    """).df()


def concentration(x):
    b = np.sort(x.n[x.n > 0].to_numpy())[::-1]
    share = b.cumsum() / b.sum()
    return pd.DataFrame([dict(top_share=q, order_share=share[int(np.ceil(q * len(b))) - 1]) for q in (.01, .05, .1, .2, .5, 1.0)])


def new_buyers(x):
    """First-time night buyers by week, against the estimated size of the night segment."""
    w = x[[f"w{i}" for i in range(1, 9)]].to_numpy()
    first = (w > 0).argmax(axis=1)[w.any(axis=1)] + 1
    n = pd.Series(first).value_counts().sort_index()
    return pd.DataFrame(dict(week=n.index, new_buyers=n.values, cumulative=n.cumsum().values))
