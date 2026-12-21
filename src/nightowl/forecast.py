"""Four-week night demand forecast. Eight weeks of history only justify simple models."""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

H = 28


def _dow(y, h):
    t = np.arange(len(y) + h)
    X = np.column_stack([np.ones(len(t)), *[(t % 7 == d).astype(float) for d in range(1, 7)]])
    return X[len(y):] @ np.linalg.lstsq(X[:len(y)], y, rcond=None)[0]


def _trend(y, h):
    t = np.arange(len(y) + h)
    X = np.column_stack([np.ones(len(t)), t])
    return X[len(y):] @ np.linalg.lstsq(X[:len(y)], y, rcond=None)[0]


def _ses(y, h):
    return np.asarray(SimpleExpSmoothing(y, initialization_method="estimated").fit().forecast(h))


def _holt(y, h):
    return np.asarray(ExponentialSmoothing(y, trend="add", damped_trend=True, initialization_method="estimated").fit().forecast(h))


MODELS = {
    "Yesterday repeated": lambda y, h: np.repeat(y[-1], h),
    "Same weekday last week": lambda y, h: np.resize(y[-7:], h),
    "Last 7 days average": lambda y, h: np.repeat(y[-7:].mean(), h),
    "Last 14 days average": lambda y, h: np.repeat(y[-14:].mean(), h),
    "Last 28 days average": lambda y, h: np.repeat(y[-28:].mean(), h),
    "All-history average": lambda y, h: np.repeat(y.mean(), h),
    "Exponential smoothing": _ses,
    "Damped Holt trend": _holt,
    "Straight-line trend": _trend,
    "Day-of-week regression": _dow,
}


def backtest(y, first=21):
    """Rolling origin: every model sees only days before the origin. 7-day and 28-day horizons."""
    rows = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for o in range(first, len(y) - 6):
            for name, f in MODELS.items():
                p = f(y[:o], min(H, len(y) - o))
                for h in (7, 28):
                    if o + h <= len(y):
                        a = y[o:o + h]
                        rows.append(dict(model=name, origin=o, horizon=h, mae=np.abs(a - p[:h]).mean(),
                                         sq=((a - p[:h])**2).mean(), actual=a.sum(), pred=p[:h].sum()))
    b = pd.DataFrame(rows)
    b["abs_total"] = (b.actual - b.pred).abs()
    g = b.groupby(["model", "horizon"])
    s = pd.DataFrame(dict(origins=g.size(), daily_mae=g.mae.mean(), daily_rmse=np.sqrt(g.sq.mean()),
                          total_wape=g.abs_total.sum() / g.actual.sum(),
                          bias=(g.pred.sum() - g.actual.sum()) / g.actual.sum())).reset_index()
    return s, b


def predict(y, sims=20000, seed=7):
    """Last-7-days level with simulated daily noise, level error and week-to-week drift.

    Drift is whatever movement between weekly totals daily noise cannot explain. It uses every
    week, including the early fall, so the interval is deliberately on the wide side.
    """
    level = y[-7:].mean()
    dispersion = max(1.0, y[-28:].var(ddof=1) / y[-28:].mean())
    k = len(y) // 7
    weekly = y[len(y) - 7 * k:].reshape(k, 7).mean(axis=1)
    noise = dispersion * level / 7
    drift = np.sqrt(max(0.0, (np.diff(weekly)**2).mean() - 2 * noise) / 7)
    rng = np.random.default_rng(seed)
    lv = level + rng.normal(0, np.sqrt(noise), (sims, 1)) + rng.normal(0, drift, (sims, H)).cumsum(axis=1)
    return level, dispersion, drift, lv + rng.normal(0, np.sqrt(dispersion * level), (sims, H))


def run(daily_total, daily_city, start="2026-11-23"):
    y = daily_total.to_numpy(float)
    summary, detail = backtest(y)
    level, disp, drift, sim = predict(y)
    dates = pd.date_range(start, periods=H)
    q = np.quantile(sim, [.1, .9, .025, .975], axis=0)
    daily = pd.DataFrame(dict(dt=dates, orders=level, lo80=q[0], hi80=q[1], lo95=q[2], hi95=q[3]))
    wk = sim.reshape(len(sim), 4, 7).sum(axis=2)
    rows = []
    for i in range(4):
        a = np.quantile(wk[:, i], [.1, .9, .025, .975])
        rows.append(dict(period=f"Week of {dates[7 * i]:%d %b}", orders=7 * level, lo80=a[0], hi80=a[1], lo95=a[2], hi95=a[3]))
    a = np.quantile(sim.sum(axis=1), [.1, .9, .025, .975])
    rows.append(dict(period="Four weeks", orders=H * level, lo80=a[0], hi80=a[1], lo95=a[2], hi95=a[3]))
    city = []
    for c in daily_city:
        lv, *_, s = predict(daily_city[c].to_numpy(float))
        a = np.quantile(s.sum(axis=1), [.025, .975])
        city.append(dict(city=c, orders=H * lv, lo95=a[0], hi95=a[1]))
    days = np.arange(len(y))
    dow = pd.get_dummies(days % 7, drop_first=True, dtype=float)
    f = sm.OLS(y, sm.add_constant(np.column_stack([days, dow]))).fit()
    r = f.f_test(np.eye(8)[2:])
    # Would these intervals have held in the past? Same function, only earlier data.
    hit = {7: [], 28: []}
    for o in range(21, len(y) - 6):
        *_, past = predict(y[:o], sims=2000)
        for h in hit:
            if o + h <= len(y):
                lo, hi = np.quantile(past[:, :h].sum(axis=1), [.025, .975])
                hit[h].append(lo <= y[o:o + h].sum() <= hi)
    info = dict(level=level, dispersion=disp, drift=drift, dow_p=float(r.pvalue), coverage7=float(np.mean(hit[7])), coverage28=float(np.mean(hit[28])), origins7=len(hit[7]), origins28=len(hit[28]),
                late_slope_p=float(stats.linregress(np.arange(28), y[-28:]).pvalue))
    return dict(summary=summary, daily=daily, weekly=pd.DataFrame(rows), city=pd.DataFrame(city), info=info)
