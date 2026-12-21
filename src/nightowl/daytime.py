"""Does night delivery add to, or steal from, daytime orders? Five angles with different weaknesses."""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm

from .experiment import Z, compare


def analyse(db, x):
    rows = []

    def add(method, question, est, se, unit, weakness, base=np.nan):
        rows.append(dict(method=method, question=question, estimate=est, lo=est - Z * se, hi=est + Z * se,
                         p=2 * norm.sf(abs(est / se)), unit=unit, base=base, weakness=weakness))

    b, o = x[x.buy == 1], x[x.buy == 0]
    d = b.d.mean() - o.d.mean()
    add("Raw comparison after launch", "Do night buyers order more by day than others?", d, np.sqrt(b.d.sem()**2 + o.d.sem()**2),
        "day orders per user", "Buyers choose to buy: self-selection", o.d.mean())
    add("Difference-in-differences", "Did night buyers' own daytime ordering change more?", b.change.mean() - o.change.mean(),
        np.sqrt(b.change.sem()**2 + o.change.sem()**2), "day orders per user", "Groups are defined by post-launch behaviour")
    # Placebo on two pre-launch halves: the same calculation should find nothing.
    h = db.sql("""SELECT customer_id, count(*) FILTER (WHERE ist >= TIMESTAMP '2026-08-31')
                  - count(*) FILTER (WHERE ist < TIMESTAMP '2026-08-31') AS ph FROM orders
                  WHERE ist < TIMESTAMP '2026-09-28' GROUP BY 1""").df().set_index("customer_id").ph
    ph = x.customer_id.map(h).fillna(0)
    pb, po = ph[x.buy == 1], ph[x.buy == 0]
    add("Placebo: same test before launch", "Were the two groups already drifting apart?", pb.mean() - po.mean(),
        np.sqrt(pb.sem()**2 + po.sem()**2), "day orders per user", "Tests only the pre-trend, not later shocks")
    r = compare(x, "d")
    add("Randomised waiver effect", "Does free night delivery change daytime orders?", r["diff"], r["se"], "day orders per user",
        "Answers for the fee, not for night opening", r["control"])

    # Within person: is a buyer less likely to order by day on a date with a night order?
    s = db.sql("""
      WITH n AS (SELECT DISTINCT customer_id, dt FROM post WHERE band = 'Night'),
           d AS (SELECT customer_id, dt, count(*) k FROM post WHERE band = 'Day' GROUP BY 1, 2)
      SELECT n.customer_id, count(*) nights, sum(coalesce(d.k, 0)) same_day
      FROM n LEFT JOIN d ON d.customer_id = n.customer_id AND d.dt = n.dt GROUP BY 1""").df()
    s = s.merge(x[["customer_id", "d"]], on="customer_id")
    ratio = lambda a, k: (a.sum() / k.sum(), (a - a.sum() / k.sum() * k) / k.mean())
    on, i1 = ratio(s.same_day, s.nights)
    off, i0 = ratio(s.d - s.same_day, 56 - s.nights)
    add("Same buyer, night-order dates vs other dates", "Does a night order replace that day's order?", on - off,
        np.sqrt((i1 - i0).var() / len(s)), "day orders per date", "Misses shifts of several days", off)

    # Stores that opened at night vs those that did not.
    k = db.sql("""SELECT dt, s.night_enabled e, count(*) n FROM orders o JOIN stores s USING (store_id) WHERE band = 'Day' GROUP BY ALL""").df()
    k["post"] = (k.dt >= "2026-09-28").astype(float)
    k["e"] = k.e.astype(float)
    X = sm.add_constant(pd.DataFrame(dict(did=k.e * k.post, e=k.e, post=k.post)))
    f = sm.OLS(np.log(k.n), X).fit(cov_type="HC1")
    add("Night stores vs day-only stores", "Did daytime volume fall where night opened?", f.params["did"], f.bse["did"],
        "log day orders per day", "Customers use several stores, so day-only stores are not a clean control")

    daily = db.sql("SELECT dt, count(*) n FROM orders WHERE band = 'Day' GROUP BY 1 ORDER BY 1").df()
    daily["post"] = (daily.dt >= "2026-09-28").astype(float)
    dow = pd.get_dummies(pd.to_datetime(daily.dt).dt.dayofweek, drop_first=True, dtype=float)
    dow.columns = [f"dow{c}" for c in dow]
    f = sm.OLS(daily.n, sm.add_constant(pd.concat([daily[["post"]], dow], axis=1))).fit(cov_type="HAC", cov_kwds=dict(maxlags=7))
    add("Total daytime orders, before vs after launch", "Did the launch dent daytime volume overall?", f.params["post"], f.bse["post"],
        "day orders per day", "No untouched city to rule out other changes", daily.n[daily.post == 0].mean())
    out = pd.DataFrame(rows)

    # Day orders gained or lost per extra night order the waiver caused (Wald ratio, delta method).
    n = compare(x, "n")
    cov = sum(np.cov(x.loc[x.t == t, "d"], x.loc[x.t == t, "n"])[0, 1] / (x.t == t).sum() for t in (0, 1))
    w = r["diff"] / n["diff"]
    var = (r["se"]**2 + w**2 * n["se"]**2 - 2 * w * cov) / n["diff"]**2
    return out, dict(wald=w, wald_lo=w - Z * np.sqrt(var), wald_hi=w + Z * np.sqrt(var))
