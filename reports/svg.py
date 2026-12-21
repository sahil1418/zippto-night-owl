"""Small vector charts for the PDFs. Each returns an <svg> string; text stays selectable."""
from html import escape

INK, MUTED, RULE, PAID, FREE, LOSS, GREY = "#17212B", "#5A6876", "#D9DFE6", "#2A6CC4", "#D9601F", "#C23B3B", "#8793A0"


def t(x, y, s, size=11, fill=INK, anchor="start", weight=400):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(s))}</text>'


def line(x1, y1, x2, y2, c=RULE, w=1, dash=""):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}"{f" stroke-dasharray={chr(34)}{dash}{chr(34)}" if dash else ""}/>'


def rect(x, y, w, h, c, r=2):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, .8):.1f}" height="{max(h, .8):.1f}" fill="{c}" rx="{r}"/>'


def svg(w, h, body, label):
    return f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{escape(label)}">{"".join(body)}</svg>'


def bars(labels, values, texts, label, w=660, row=24, left=250, highlight=None):
    """Horizontal bars around zero; losses red, gains blue, the value always written out."""
    lo, hi = min(0, *values), max(0, *values)
    k = (w - left - 90) / (hi - lo)
    z = left + 8 - lo * k
    out = []
    for i, (a, v, s) in enumerate(zip(labels, values, texts)):
        y = i * row + 4
        if highlight == i:
            out.append(f'<rect x="0" y="{y - 2:.1f}" width="{w}" height="{row}" fill="#F0F3F7"/>')
        out += [t(left, y + row / 2 + 2, a, anchor="end", weight=600 if highlight == i else 400), rect(z + min(v, 0) * k, y + 3, abs(v) * k, row - 10, LOSS if v < 0 else PAID),
                t(z + max(v, 0) * k + 6, y + row / 2 + 2, s, weight=600 if highlight == i else 400)]
    out.append(line(z, 0, z, len(values) * row + 6, GREY))
    return svg(w, len(values) * row + 8, out, label)


def waterfall(steps, label, w=660, h=205):
    """steps: (name, value, 'total' | 'step', text)."""
    base, tops, run = 0, [], 0
    for _, v, kind, _ in steps:
        a, b = (0, v) if kind == "total" else (run, run + v)
        run = b
        tops.append((a, b))
    lo, hi = min(min(p) for p in tops), max(max(p) for p in tops)
    k = (h - 62) / (hi - lo)
    y0 = 18 + hi * k
    cw = w / len(steps)
    out = [line(0, y0, w, y0, GREY)]
    for i, ((n, v, kind, s), (a, b)) in enumerate(zip(steps, tops)):
        x, top = i * cw + cw * .16, y0 - max(a, b) * k
        ht = abs(b - a) * k
        out.append(rect(x, top, cw * .68, ht, "#40566E" if kind == "total" else PAID if v > 0 else LOSS))
        below = v < 0
        out.append(t(i * cw + cw / 2, top + ht + 13 if below else top - 5, s, anchor="middle", weight=600))
        if i < len(steps) - 1:
            out.append(line(x + cw * .68, y0 - b * k, x + cw, y0 - b * k, GREY, .8))
        out.append(t(i * cw + cw / 2, h - 6, n, 10.5, MUTED, "middle"))
    return svg(w, h, out, label)


def lift(rows, label, w=660, h=205):
    """rows: (week, value, lo, hi) in percent."""
    lo, hi = -12, 52
    k, left = (h - 40) / (hi - lo), 38
    y = lambda v: 12 + (hi - v) * k
    cw = (w - left - 10) / len(rows)
    out = []
    for g in (0, 10, 20, 30, 40, 50):
        out += [line(left, y(g), w, y(g), GREY if g == 0 else "#E9EDF1"), t(left - 6, y(g) + 4, f"{g}%", 10, MUTED, "end")]
    pts = []
    for i, (wk, v, a, b) in enumerate(rows):
        x = left + cw * (i + .5)
        pts.append(f"{x:.1f},{y(v):.1f}")
        out += [line(x, y(a), x, y(b), "#E3A27F", 3), t(x, y(b) - 5, f"{'+' if round(v) > 0 else ''}{v:.0f}%".replace("-0%", "0%"), 11, INK, "middle", 600), t(x, h - 6, f"Week {wk}", 10.5, MUTED, "middle")]
    out.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{FREE}" stroke-width="2"/>')
    out += [f'<circle cx="{p.split(",")[0]}" cy="{p.split(",")[1]}" r="4" fill="{FREE}" stroke="#fff" stroke-width="1"/>' for p in pts]
    return svg(w, h, out, label)


def store_loads(rows, need, label, w=660, h=190):
    """rows: (store, city, orders per night). Bars against one break-even line."""
    k, left = (h - 48) / 52, 26
    y = lambda v: h - 34 - v * k
    cw = (w - left) / len(rows)
    out = []
    for g in (0, 10, 20, 30, 40, 50):
        out += [line(left, y(g), w, y(g), GREY if g == 0 else "#E9EDF1"), t(left - 5, y(g) + 4, g, 10, MUTED, "end")]
    for i, (s, city, v) in enumerate(rows):
        x = left + i * cw
        out += [rect(x + cw * .14, y(v), cw * .72, v * k, PAID), t(x + cw / 2, y(v) + 13, f"{v:.0f}", 10.5, "#fff", "middle", 600), t(x + cw / 2, h - 20, s[1:], 8.5, MUTED, "middle")]
    for j in range(0, len(rows), 4):
        out.append(t(left + (j + 2) * cw, h - 5, rows[j][1], 11, INK, "middle", 600))
    out += [line(left, y(need), w, y(need), LOSS, 1.6, "5 3"), rect(w - 122, y(need) - 17, 122, 14, "#fff", 0), t(w - 2, y(need) - 5, f"Break-even {need:.0f} orders", 11, LOSS, "end", 600)]
    return svg(w, h, out, label)


def habit(rows, label, w=320, h=185):
    """rows: (orders, actual %, expected %)."""
    k, left = (h - 46) / 28, 28
    y = lambda v: h - 32 - v * k
    cw = (w - left) / len(rows)
    out = []
    for g in (0, 10, 20):
        out += [line(left, y(g), w, y(g), GREY if g == 0 else "#E9EDF1"), t(left - 5, y(g) + 4, f"{g}%", 10, MUTED, "end")]
    for i, (n, a, e) in enumerate(rows):
        x = left + i * cw
        out += [rect(x + cw * .16, y(a), cw * .68, a * k, PAID), line(x + cw * .08, y(e), x + cw * .92, y(e), INK, 2.4), t(x + cw / 2, h - 19, n, 10, MUTED, "middle")]
    out.append(t(left + (w - left) / 2, h - 4, "Night orders in eight weeks", 10, MUTED, "middle"))
    out += [rect(w - 142, 2, 10, 10, PAID), t(w - 128, 11, "Actual paid buyers", 10.5), line(w - 143, 22, w - 131, 22, INK, 2.4), t(w - 128, 26, "No-habit model", 10.5)]
    return svg(w, h, out, label)


def reorder(series, xs, label, w=320, h=185):
    """series: (name, colour, values in percent)."""
    k, left = (h - 46) / 100, 32
    y = lambda v: h - 32 - v * k
    cw = (w - left) / len(xs)
    out = []
    for g in (0, 25, 50, 75, 100):
        out += [line(left, y(g), w, y(g), GREY if g == 0 else "#E9EDF1"), t(left - 5, y(g) + 4, f"{g}%", 10, MUTED, "end")]
    for i, x in enumerate(xs):
        out.append(t(left + cw * (i + .5), h - 19, x, 10, MUTED, "middle"))
    out.append(t(left + (w - left) / 2, h - 4, "After night order number", 10, MUTED, "middle"))
    for j, (name, c, vs) in enumerate(series):
        pts = [(left + cw * (i + .5), y(v)) for i, v in enumerate(vs)]
        out.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}" fill="none" stroke="{c}" stroke-width="2"/>')
        out += [f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.4" fill="{c}"/>' for a, b in pts]
        out += [line(left + 8 + 95 * j, y(16), left + 22 + 95 * j, y(16), c, 2.4), t(left + 26 + 95 * j, y(16) + 4, name, 10.5)]
    return svg(w, h, out, label)


def forecast(hist, fc, ticks, label, w=660, h=190):
    """hist: values; fc: (mid, lo80, hi80, lo95, hi95); ticks: (index, text)."""
    lo, hi, left = 380, 650, 32
    k, n = (h - 34) / (hi - lo), len(hist) + len(fc)
    y, x = lambda v: 8 + (hi - v) * k, lambda i: left + i * (w - left - 4) / (n - 1)
    out = []
    for g in (400, 450, 500, 550, 600, 650):
        out += [line(left, y(g), w, y(g), "#E9EDF1"), t(left - 5, y(g) + 4, g, 10, MUTED, "end")]
    m = len(hist)
    for a, b, o in ((3, 4, .13), (1, 2, .2)):
        pts = [(x(m + i), y(r[b])) for i, r in enumerate(fc)] + [(x(m + i), y(r[a])) for i, r in reversed(list(enumerate(fc)))]
        out.append(f'<polygon points="{" ".join(f"{p:.1f},{q:.1f}" for p, q in pts)}" fill="{PAID}" fill-opacity="{o}"/>')
    out.append(f'<polyline points="{" ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(hist))}" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    out.append(f'<polyline points="{" ".join(f"{x(m + i):.1f},{y(r[0]):.1f}" for i, r in enumerate(fc))}" fill="none" stroke="{PAID}" stroke-width="2.2" stroke-dasharray="6 4"/>')
    out += [t(x(i), h - 6, s, 10, MUTED, "middle") for i, s in ticks]
    out += [t(x(m + len(fc) / 2), y(630), "Forecast, 80% and 95% ranges", 11, PAID, "middle", 600), t(x(m / 2), y(630), "Actual night orders per day", 11, INK, "middle", 600)]
    return svg(w, h, out, label)
