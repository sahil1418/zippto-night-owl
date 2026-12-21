"""Free-delivery experiment. Intention to treat; the customer is the unit of inference throughout."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests

from .config import CITIES

Z = stats.norm.ppf(.975)


def _arm(x, num, den):
    """Ratio of sums with a user-level delta-method variance. den='one' gives an ordinary mean."""
    a, b = x[num].to_numpy(), x[den].to_numpy()
    r = a.sum() / b.sum()
    return r, ((a - r * b) / b.mean()).var(ddof=1) / len(a)


def compare(x, num, den="one"):
    c, vc = _arm(x[x.t == 0], num, den)
    f, vf = _arm(x[x.t == 1], num, den)
    se = np.sqrt(vc + vf)
    d = f - c
    rel = f / c - 1 if c > 0 else np.nan
    rse = np.sqrt(vf / c**2 + vc * f**2 / c**4) if c > 0 else np.nan
    return dict(control=c, treatment=f, diff=d, se=se, lo=d - Z * se, hi=d + Z * se, p=2 * stats.norm.sf(abs(d / se)),
                rel=rel, rel_lo=rel - Z * rse, rel_hi=rel + Z * rse, rel_se=rse)


# key, label, numerator, denominator, scale, unit, family, method, reading
METRICS = [
    ("orders_user", "Night orders per assigned user", "n", "one", 1, "orders", "primary", "Welch / user mean",
     "Real increase in frequency"),
    ("conversion", "Placed a night order", "buy", "one", 100, "%", "primary", "Two-proportion z",
     "No detectable new buyers; a gain above about 1.1 points is unlikely"),
    ("night_cm_user", "Night contribution before store cost, per user", "n_cm", "one", 1, "₹", "primary", "Welch / user mean",
     "The waiver costs more than its extra orders earn"),
    ("total_cm_user", "24-hour contribution before store cost, per user", "total_cm", "one", 1, "₹", "primary", "Welch / user mean",
     "Daytime does not pay the loss back"),
    ("two_plus", "Placed 2+ night orders (all users)", "two", "one", 100, "%", "secondary", "Two-proportion z",
     "Existing night buyers order again more often"),
    ("night_gmv_user", "Night GMV per user", "n_gmv", "one", 1, "₹", "secondary", "Welch / user mean", "Follows order count"),
    ("day_orders_user", "Day orders per user", "d", "one", 1, "orders", "secondary", "Welch / user mean",
     "Neither displacement nor spillover is detectable"),
    ("day_cm_user", "Day contribution per user", "d_cm", "one", 1, "₹", "secondary", "Welch / user mean",
     "Even the top of the interval is below the night loss"),
    ("orders_buyer", "Night orders per buyer", "n", "buy", 1, "orders", "conditional", "Delta method", "Frequency, not reach"),
    ("aov", "Night average order value", "n_gmv", "n", 1, "₹", "conditional", "Delta method", "Baskets do not change"),
    ("refund_rate", "Night refund rate", "n_refund", "n_gmv", 100, "%", "conditional", "Delta method", "No quality difference"),
    ("on_time", "Night on-time rate", "n_ontime", "n", 100, "%", "conditional", "Delta method", "Same service in both arms"),
    ("night_cm_order", "Night contribution per order, before store cost", "n_cm", "n", 1, "₹", "conditional", "Delta method",
     "Almost exactly the ₹25 given away"),
    ("alloc_cm_order", "Night contribution per order, after store cost", "n_alloc", "n", 1, "₹", "conditional", "Delta method",
     "Descriptive: store cost is shared by both arms"),
]


def effects(x):
    rows = []
    for key, label, num, den, k, unit, family, method, reading in METRICS:
        r = compare(x, num, den)
        for f in ("control", "treatment", "diff", "se", "lo", "hi"):
            r[f] *= k
        rows.append(dict(key=key, label=label, unit=unit, family=family, method=method, **r, reading=reading))
    e = pd.DataFrame(rows)
    # Holm within the pre-stated primary family; Benjamini-Hochberg for everything else.
    prim = e.family.eq("primary")
    e.loc[prim, "p_adj"] = multipletests(e.p[prim], method="holm")[1]
    e.loc[~prim, "p_adj"] = multipletests(e.p[~prim], method="fdr_bh")[1]
    e["significant"] = e.p_adj < .05
    return e


def balance(x):
    """Pre-launch comparisons. Large p-values and |SMD| < 0.1 are what random assignment should give."""
    f, c = x[x.t == 1], x[x.t == 0]
    rows = [dict(check="Sample ratio (50:50)", control=len(c), treatment=len(f), smd=np.nan,
                 p=stats.chisquare([len(c), len(f)]).pvalue, method="Chi-square goodness of fit"),
            dict(check="City mix", control=np.nan, treatment=np.nan, smd=np.nan,
                 p=stats.chi2_contingency(pd.crosstab(x.city, x.t)).pvalue, method="Chi-square independence")]
    for label, num, den in [("Pre-launch orders per user", "pre_orders", "one"), ("Pre-launch GMV per user", "pre_gmv", "one"),
                            ("Pre-launch AOV", "pre_gmv", "pre_orders"), ("Pre-launch refund rate", "pre_refund", "pre_gmv"),
                            ("Pre-launch contribution per user", "pre_cm", "one"), ("Account age in days", "tenure", "one")]:
        r = compare(x, num, den)
        smd = (r["diff"] / np.sqrt((f[num].var() + c[num].var()) / 2)) if den == "one" else np.nan
        rows.append(dict(check=label, control=r["control"], treatment=r["treatment"], smd=smd, p=r["p"],
                         method="Welch" if den == "one" else "Delta method"))
    X = sm.add_constant(np.column_stack([x[["pre_orders", "pre_gmv", "pre_refund", "tenure"]],
                                         pd.get_dummies(x.city, drop_first=True, dtype=float)]))
    fit = sm.OLS(x.t, X).fit()
    rows.append(dict(check="All of the above jointly", control=np.nan, treatment=np.nan, smd=np.nan, p=fit.f_pvalue,
                     method="F-test, assignment regressed on covariates"))
    b = pd.DataFrame(rows)
    b["p_holm"] = multipletests(b.p, method="holm")[1]
    return b


def bootstrap(x, reps=4000, seed=20260928):
    """Resample whole users within each arm. Returns draws of the headline quantities."""
    cols = ["n", "n_cm", "early", "late", "total_cm"]
    data = [x.loc[x.t == t, cols].to_numpy() for t in (0, 1)]
    chunk = 250

    def draw(ss):                       # each chunk has its own seeded stream, so thread order cannot matter
        rng = np.random.default_rng(ss)
        return [np.array([np.bincount(rng.integers(0, len(a), len(a)), minlength=len(a)) @ a for _ in range(chunk)]) / len(a)
                for a in data]

    with ThreadPoolExecutor(4) as pool:
        parts = list(pool.map(draw, np.random.SeedSequence(seed).spawn(reps // chunk)))
    c, f = (np.concatenate([p[i] for p in parts]) for i in (0, 1))
    return pd.DataFrame({"lift": f[:, 0] / c[:, 0] - 1, "night_cm": f[:, 1] - c[:, 1],
                         "early_lift": f[:, 2] / c[:, 2] - 1, "late_lift": f[:, 3] / c[:, 3] - 1,
                         "total_cm": f[:, 4] - c[:, 4]})


def robustness(x, boot):
    """The same two effects under methods that fail in different ways."""
    rows = []

    def add(method, why, d, lo, hi, v, vlo, vhi):
        rows.append(dict(method=method, why=why, orders=d, orders_lo=lo, orders_hi=hi, cm=v, cm_lo=vlo, cm_hi=vhi))

    base, basev = compare(x, "n"), compare(x, "n_cm")
    add("User means, Welch interval (published)", "42,000 independent users; the mean is close to normal",
        base["diff"], base["lo"], base["hi"], basev["diff"], basev["lo"], basev["hi"])
    ctrl = base["control"]
    q = boot.quantile([.025, .975])
    add("User bootstrap, 4,000 draws", "No normality assumption", base["diff"], q.lift.iloc[0] * ctrl, q.lift.iloc[1] * ctrl,
        basev["diff"], q.night_cm.iloc[0], q.night_cm.iloc[1])

    city = pd.get_dummies(x.city, drop_first=True, dtype=float)
    X = sm.add_constant(pd.concat([x[["t", "pre_orders", "pre_gmv", "tenure"]], city], axis=1))
    a, b = (sm.OLS(x[k], X).fit(cov_type="HC1") for k in ("n", "n_cm"))
    add("Regression adjusted, robust errors", "Absorbs the small account-age imbalance",
        a.params["t"], *a.conf_int().loc["t"], b.params["t"], *b.conf_int().loc["t"])

    def cuped(y):
        theta = np.cov(x[y], x.pre_orders)[0, 1] / x.pre_orders.var()
        z = x.assign(z=x[y] - theta * (x.pre_orders - x.pre_orders.mean()))
        return compare(z, "z")
    a, b = cuped("n"), cuped("n_cm")
    add("CUPED on pre-launch orders", f"Correlation is {np.corrcoef(x.n, x.pre_orders)[0, 1]:.3f}, so it cannot reduce variance here",
        a["diff"], a["lo"], a["hi"], b["diff"], b["lo"], b["hi"])

    cap = x.n[x.n > 0].quantile(.99)
    w = x.assign(n=x.n.clip(upper=cap), n_cm=np.where(x.n > cap, x.n_cm * cap / x.n.clip(lower=1), x.n_cm))
    a, b = compare(w, "n"), compare(w, "n_cm")
    add(f"Heaviest 1% of buyers capped at {cap:.0f} orders", "Checks that a few extreme users do not drive it",
        a["diff"], a["lo"], a["hi"], b["diff"], b["lo"], b["hi"])
    return pd.DataFrame(rows)


def by_city(x):
    rows = []
    for c in CITIES:
        s = x[x.city == c]
        o, v, b = compare(s, "n"), compare(s, "n_cm"), compare(s, "buy")
        rows.append(dict(city=c, users=len(s), control=o["control"], treatment=o["treatment"], lift=o["rel"], lift_lo=o["rel_lo"],
                         lift_hi=o["rel_hi"], lift_se=o["rel_se"], cm=v["diff"], cm_lo=v["lo"], cm_hi=v["hi"], conv=b["diff"], p=o["p"]))
    d = pd.DataFrame(rows)
    w = 1 / d.lift_se**2
    d["heterogeneity_p"] = stats.chi2.sf((w * (d.lift - (w * d.lift).sum() / w.sum())**2).sum(), len(d) - 1)
    return d


def weekly(x):
    rows = []
    for i in range(1, 9):
        r = compare(x, f"w{i}")
        rows.append(dict(week=i, control=r["control"], treatment=r["treatment"], diff=r["diff"], lift=r["rel"], lo=r["rel_lo"],
                         hi=r["rel_hi"], p=r["p"], mde=(Z + stats.norm.ppf(.8)) * r["se"] / r["control"]))
    w = pd.DataFrame(rows)
    w["p_holm"] = multipletests(w.p, method="holm")[1]
    return w


def novelty(x, boot):
    """Tests of fading that use one number per user, so repeated weeks never inflate the sample."""
    e, l = compare(x, "early"), compare(x, "late")
    k = np.arange(8) - 3.5
    z = x.assign(slope=x[[f"w{i}" for i in range(1, 9)]].to_numpy() @ k / (k @ k))
    s = compare(z, "slope")
    z2 = x.assign(last2=x.w7 + x.w8)
    l2 = compare(z2, "last2")
    gap = boot.early_lift - boot.late_lift
    return dict(early_lift=e["rel"], early_lo=e["rel_lo"], early_hi=e["rel_hi"], late_lift=l["rel"], late_lo=l["rel_lo"],
                late_hi=l["rel_hi"], late_p=l["p"], last2_lift=l2["rel"], last2_lo=l2["rel_lo"], last2_hi=l2["rel_hi"],
                gap=e["rel"] - l["rel"], gap_lo=gap.quantile(.025), gap_hi=gap.quantile(.975),
                slope=s["diff"], slope_lo=s["lo"], slope_hi=s["hi"], slope_p=s["p"],
                control_slope=z.slope[z.t == 0].mean(), control_slope_se=z.slope[z.t == 0].sem())


def power(x):
    """Smallest true effect this sample would detect 80% of the time at the 5% level."""
    m = Z + stats.norm.ppf(.8)
    rows = []
    for label, key, scale, unit in [("Night orders per user", "n", 1, "orders"), ("Conversion", "buy", 100, "points"),
                                    ("Night contribution per user", "n_cm", 1, "₹"), ("Day orders per user", "d", 1, "orders"),
                                    ("Day contribution per user", "d_cm", 1, "₹")]:
        r = compare(x, key)
        rows.append(dict(metric=label, unit=unit, mde=m * r["se"] * scale, mde_rel=m * r["se"] / r["control"],
                         observed=r["diff"] * scale))
    return pd.DataFrame(rows)


def breakeven_lift(x):
    """Order lift the waiver would need for night contribution per user to match the paid arm."""
    c = compare(x, "n_cm", "n")
    return c["control"] / c["treatment"] - 1
