"""Plotly figures. One look, one axis each, colour by meaning."""
import textwrap

import numpy as np
import plotly.graph_objects as go

from .data import ARM_LABEL, WEEK_START
from .ui import FREE, GAIN, INK, LOSS, MUTED, NEUTRAL, PAID, RULE
from nightowl.formatting import count, inr, money, pct

FONT = dict(family='"Source Sans", "Source Sans 3", "Segoe UI", sans-serif', size=14, color=INK)


def base(fig, height=300, legend=False, left=8, bottom=8, top=12):
    fig.update_layout(height=height, margin=dict(l=left, r=12, t=30 if legend else top, b=bottom), font=FONT, plot_bgcolor="#fff", paper_bgcolor="#fff",
                      showlegend=legend, legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None), bargap=.32,
                      hoverlabel=dict(bgcolor="#fff", bordercolor=RULE, font=dict(color=INK, size=13)))
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=RULE, tickfont=dict(color=MUTED), automargin=True, title_font=dict(color=MUTED, size=12))
    fig.update_yaxes(gridcolor="#E9EDF1", zeroline=False, tickfont=dict(color=MUTED), automargin=True, title_font=dict(color=MUTED, size=12))
    return fig


def signed_bars(labels, values, fmt=money, height=None, horizontal=True, hover=None):
    """Bars around zero. The sign is written on every label, so colour is never the only cue."""
    values = list(values)
    txt = [fmt(v) for v in values]
    col = [LOSS if v < 0 else GAIN for v in values]
    hov = hover or [f"{a}: {t}" for a, t in zip(labels, txt)]
    lo, hi = min(0, *values), max(0, *values)
    span = hi - lo or 1
    if horizontal:
        # Values sit right of the bar, or right of zero for a loss, so they never run into the category names on a phone.
        names, rng = [wrap(str(a), 17) for a in labels], [lo, hi + .42 * span]
        f = go.Figure([go.Bar(y=names, x=values, orientation="h", marker=dict(color=col, cornerradius=3), hovertext=hov, hoverinfo="text"),
                       go.Scatter(y=names, x=[max(v, 0) for v in values], text=[f" {t}" for t in txt], mode="text", textposition="middle right", cliponaxis=False, hoverinfo="skip")])
        base(f, height or 46 * len(values) + 40)
        f.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(color=INK, size=14), ticksuffix=" ")
        f.update_xaxes(showticklabels=False, range=rng, showline=False)
        f.add_vline(x=0, line=dict(color=NEUTRAL, width=1))
    else:
        f = go.Figure(go.Bar(x=list(labels), y=values, marker=dict(color=col, cornerradius=3), text=txt if len(values) <= 12 else None, textposition="outside", cliponaxis=False, hovertext=hov, hoverinfo="text"))
        base(f, height or 300)
        rng = [lo - (.12 * span if lo < 0 else 0), hi + (.12 * span if hi > 0 else 0)]
        f.update_yaxes(range=rng, showticklabels=len(values) > 12)
        f.add_hline(y=0, line=dict(color=NEUTRAL, width=1))
    return f


def weekly_line(weeks, values, fmt, height=230, color=PAID, zero=False):
    x = [f"W{w}" for w in weeks]
    f = go.Figure(go.Scatter(x=x, y=list(values), mode="lines+markers", line=dict(color=color, width=2), marker=dict(size=8),
                             hovertext=[f"Week of {WEEK_START[w]:%d %b}: {fmt(v)}" for w, v in zip(weeks, values)], hoverinfo="text"))
    base(f, height)
    if zero:
        f.add_hline(y=0, line=dict(color=NEUTRAL, width=1))
    for i in {0, len(x) - 1}:
        f.add_annotation(x=x[i], y=values.iloc[i], text=fmt(values.iloc[i]), showarrow=False, yshift=15, font=dict(size=12, color=INK))
    f.update_yaxes(rangemode="tozero" if zero else "normal", nticks=5)
    return f


def waterfall(r):
    """Per-order bridge from goods margin to contribution."""
    n = r.orders
    steps = [("Goods margin", r.goods_margin / n, "absolute"), ("Delivery fee", r.fee / n, "relative"), ("Rider", -r.rider / n, "relative"),
             ("Packing", -r.packaging / n, "relative"), ("Before store", 0, "total"), ("Store cost", -r.store_cost / n, "relative"), ("Final result", 0, "total")]
    values = [r.goods_margin / n, r.fee / n, -r.rider / n, -r.packaging / n, r.variable_cm / n, -r.store_cost / n, r.cm / n]
    f = go.Figure(go.Waterfall(x=[s[0].replace(" ", "<br>") for s in steps], y=[s[1] for s in steps], measure=[s[2] for s in steps], text=[inr(v) for v in values], textposition="outside", cliponaxis=False,
                               connector=dict(line=dict(color=RULE, width=1)), increasing=dict(marker=dict(color=GAIN)), decreasing=dict(marker=dict(color=LOSS)),
                               totals=dict(marker=dict(color="#40566E")), hovertext=[f"{s[0]}: {inr(v)} per order" for s, v in zip(steps, values)], hoverinfo="text"))
    base(f, 330)
    top = (r.goods_margin + r.fee) / n
    f.update_yaxes(range=[min(0, r.cm / n) - top * .16, top * 1.14], showticklabels=False)
    f.update_xaxes(tickangle=0, tickfont=dict(size=12))
    f.update_traces(textfont=dict(size=12))
    f.add_hline(y=0, line=dict(color=NEUTRAL, width=1))
    return f


def hour_heat(d, cities):
    """City by hour, contribution per order. Grey is zero, red loses, blue earns."""
    p = d.pivot(index="city", columns="hr", values="cm_per_order").reindex(cities)
    o = d.pivot(index="city", columns="hr", values="orders").reindex(cities)
    hov = [[f"{c}, {h:02d}:00<br>{inr(p.loc[c, h])} per order<br>{count(o.loc[c, h])} orders" for h in p.columns] for c in p.index]
    m = float(np.nanmax(np.abs(p.to_numpy())))
    few = len(p.columns) <= 8
    f = go.Figure(go.Heatmap(z=p.to_numpy(), x=[f"{h:02d}" for h in p.columns], y=list(p.index), colorscale=[[0, "#B32F2F"], [.5, "#EEF0F2"], [1, "#1F5FBF"]], zmin=-m, zmax=m, xgap=2, ygap=2,
                             hovertext=hov, hoverinfo="text", text=[[f"₹{v:.0f}".replace("₹-", "−₹") for v in row] for row in p.to_numpy()], texttemplate="%{text}" if few else None,
                             colorbar=dict(title="₹ per order", thickness=10, len=.9, tickfont=dict(size=11, color=MUTED))))
    base(f, 60 + 48 * len(p.index))
    f.update_xaxes(title_text="Hour of day (IST)", type="category")
    f.update_yaxes(autorange="reversed", showgrid=False)
    return f


def lift(w):
    x = [f"W{i}" for i in w.week]
    f = go.Figure()
    f.add_trace(go.Scatter(x=x, y=100 * w.lift, mode="lines+markers", line=dict(color=FREE, width=2), marker=dict(size=9),
                           error_y=dict(type="data", symmetric=False, array=100 * (w.hi - w.lift), arrayminus=100 * (w.lift - w.lo), color="#E3A27F", thickness=2, width=0),
                           hovertext=[f"Week {r.week}: {pct(100 * r.lift, 1, True)}<br>95% CI {pct(100 * r.lo, 1)} to {pct(100 * r.hi, 1)}" for r in w.itertuples()], hoverinfo="text"))
    base(f, 320)
    for i, r in enumerate(w.itertuples()):
        f.add_annotation(x=x[i], y=100 * r.hi, text=pct(100 * r.lift, 0, True), showarrow=False, yshift=11, font=dict(size=12))
    f.add_hline(y=0, line=dict(color=NEUTRAL, width=1))
    f.update_yaxes(ticksuffix="%", title_text="Lift in night orders per user", range=[-12, 54])
    return f


def wrap(text, width=26):
    """Break a long axis label onto two lines."""
    return text if len(text) <= width else "<br>".join(textwrap.wrap(text, width))


SHORT = {"Night contribution before store cost, per user": "Night contribution per user", "24-hour contribution before store cost, per user": "24-hour contribution per user",
         "Night contribution per order, before store cost": "Night contribution per order", "Placed 2+ night orders (all users)": "Placed 2+ night orders"}


def forest(e):
    """Relative effects with intervals, so metrics in different units share one axis."""
    e = e[e.rel.notna()].iloc[::-1]
    col = [NEUTRAL if r.rel_lo <= 0 <= r.rel_hi else (GAIN if r.rel > 0 else LOSS) for r in e.itertuples()]
    f = go.Figure(go.Scatter(x=100 * e.rel, y=[SHORT.get(a, a) for a in e.label], mode="markers", marker=dict(size=10, color=col),
                             error_x=dict(type="data", symmetric=False, array=100 * (e.rel_hi - e.rel), arrayminus=100 * (e.rel - e.rel_lo), color="#A9B4BF", thickness=2, width=0),
                             hovertext=[f"{r.label}<br>{pct(100 * r.rel, 1, True)} (95% CI {pct(100 * r.rel_lo, 1)} to {pct(100 * r.rel_hi, 1)})" for r in e.itertuples()], hoverinfo="text"))
    base(f, 34 * len(e) + 60, left=8)
    f.add_vline(x=0, line=dict(color=NEUTRAL, width=1))
    f.update_xaxes(ticksuffix="%", dtick=20, tickangle=0, range=[-46, 24], showgrid=True, gridcolor="#E9EDF1")
    f.update_yaxes(showgrid=False, tickfont=dict(color=INK, size=13), ticksuffix=" ")
    return f


def habit_fit(d):
    c = d[d.arm == "control"]
    x = [str(k) if k < 10 else "10+" for k in c.orders]
    f = go.Figure([go.Bar(x=x, y=100 * c.actual, name="Actual paid buyers", marker=dict(color=PAID, cornerradius=3), hovertemplate="%{x} orders: %{y:.1f}% of buyers<extra>Actual</extra>"),
                   go.Scatter(x=x, y=100 * c.expected, name="No-habit benchmark", mode="markers", marker=dict(size=11, color=INK, symbol="line-ew-open", line=dict(width=3)), hovertemplate="%{x} orders: %{y:.1f}%<extra>No-habit benchmark</extra>")])
    base(f, 300, legend=True)
    f.update_xaxes(title_text="Night orders in eight weeks", type="category")
    f.update_yaxes(ticksuffix="%")
    return f


def two_arms(d, x, y, xt, suffix="%", height=290, mode="lines", scale=100):
    f = go.Figure()
    for arm, col in (("control", PAID), ("free_delivery", FREE)):
        s = d[d.arm == arm]
        f.add_trace(go.Scatter(x=s[x], y=scale * s[y], name=ARM_LABEL[arm], mode=mode, line=dict(color=col, width=2), marker=dict(size=8), hovertemplate=f"%{{x}}: %{{y:.1f}}{suffix}<extra>{ARM_LABEL[arm]}</extra>"))
    base(f, height, legend=True)
    f.update_xaxes(title_text=xt, type="category" if d[x].dtype == object else None)
    f.update_yaxes(ticksuffix=suffix, rangemode="tozero")
    return f


def cohort_heat(d, arm):
    c = d[(d.arm == arm) & (d.age > 0)]
    p = c.pivot(index="cohort", columns="age", values="active") * 100
    n = d[d.arm == arm].drop_duplicates("cohort").set_index("cohort").buyers
    f = go.Figure(go.Heatmap(z=p.to_numpy(), x=[str(k) for k in p.columns], y=[f"Week {k} ({count(n[k])})" for k in p.index], colorscale=[[0, "#EAF1FA"], [1, "#1B5BB0"]], zmin=20, zmax=45, xgap=2, ygap=2,
                             text=[["" if v != v else f"{v:.0f}%" for v in row] for row in p.to_numpy()], texttemplate="%{text}", showscale=False, hovertemplate="%{y}, %{x} weeks later: %{z:.1f}% ordered<extra></extra>"))
    base(f, 300)
    f.update_xaxes(title_text="Weeks after first night order", type="category")
    f.update_yaxes(autorange="reversed", showgrid=False)
    return f


def forecast(hist, fc):
    f = go.Figure()
    f.add_trace(go.Scatter(x=list(fc.dt) + list(fc.dt[::-1]), y=list(fc.hi95) + list(fc.lo95[::-1]), fill="toself", fillcolor="rgba(42,108,196,.13)", line=dict(width=0), name="95% range", hoverinfo="skip"))
    f.add_trace(go.Scatter(x=list(fc.dt) + list(fc.dt[::-1]), y=list(fc.hi80) + list(fc.lo80[::-1]), fill="toself", fillcolor="rgba(42,108,196,.20)", line=dict(width=0), name="80% range", hoverinfo="skip"))
    f.add_trace(go.Scatter(x=hist.dt, y=hist.n, name="Actual", mode="lines", line=dict(color=INK, width=1.6), hovertemplate="%{x|%a %d %b}: %{y:.0f} orders<extra></extra>"))
    f.add_trace(go.Scatter(x=fc.dt, y=fc.orders, name="Forecast", mode="lines", line=dict(color=PAID, width=2.5, dash="dash"), hovertemplate="%{x|%a %d %b}: %{y:.0f} expected<extra></extra>"))
    base(f, 330, legend=True)
    f.update_yaxes(title_text="Night orders a day", range=[380, 660])
    return f


def answer_chart(spec, table):
    """Chart for an assistant answer, chosen by the engine and never by the question text."""
    x, y = spec["x"], spec["y"]
    if spec["kind"] == "lift":
        f = signed_bars(table[x], table[y], lambda v: pct(v, 1, True), horizontal=False)
    elif spec["kind"] == "line":
        f = base(go.Figure(go.Scatter(x=table[x], y=table[y], mode="lines+markers", line=dict(color=PAID, width=2), marker=dict(size=8))), 260)
    else:
        pc = "rate" in y.lower() or "within" in y.lower()
        fmt = (lambda v: pct(v, 1)) if pc else (lambda v: money(v)) if any(k in y for k in ("contribution", "GMV", "result", "cost", "fees", "Discounts")) else count if y in ("Orders", "Buyers") else inr
        f = signed_bars(table[x], table[y], fmt, height=max(170, 30 * len(table) + 40))
    return f
