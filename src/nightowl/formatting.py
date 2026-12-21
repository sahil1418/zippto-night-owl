"""Number formats shared by the dashboard, the assistant and the PDFs."""


def _group(n):
    """Indian digit grouping: 1234567 -> 12,34,567."""
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(parts + [tail])


def _missing(v):
    return v is None or v != v


def count(v):
    return "n/a" if _missing(v) else ("−" if round(v) < 0 else "") + _group(abs(int(round(v))))


def inr(v, digits=2, sign=False):
    if _missing(v):
        return "n/a"
    r = round(abs(v), digits)
    whole = int(r)
    body = _group(whole) + (f"{r - whole:.{digits}f}"[1:] if digits else "")
    return ("−" if v < 0 and r else "+" if sign and r else "") + "₹" + body


def money(v, sign=False):
    """Compact rupees: crore, lakh, or whole rupees below one lakh."""
    if _missing(v):
        return "n/a"
    s, a = ("−" if v < 0 else "+" if sign and v > 0 else ""), abs(v)
    if a >= 1e7:
        return f"{s}₹{a / 1e7:.2f} crore"
    if a >= 1e5:
        return f"{s}₹{a / 1e5:.2f} lakh"
    return f"{s}₹{_group(int(round(a)))}"


def pct(v, digits=2, sign=False):
    if _missing(v):
        return "n/a"
    r = round(v, digits)
    return ("−" if r < 0 else "+" if sign and r > 0 else "") + f"{abs(r):.{digits}f}%"


def num(v, digits=2, sign=False):
    if _missing(v):
        return "n/a"
    r = round(v, digits)
    return ("−" if r < 0 else "+" if sign and r > 0 else "") + _group(int(abs(r))) + (f"{abs(r) % 1:.{digits}f}"[1:] if digits else "")
