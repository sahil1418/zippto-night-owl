"""Distinct-buyer counts for every contiguous week range. These cannot be summed from the cube."""
import numpy as np
import pandas as pd

from .config import BANDS

RANGES = [(a, b) for a in range(8) for b in range(a, 8)]


def buyer_cube(db):
    f = db.sql("""SELECT customer_id, city, arm, store_id, hr,
                  (date_diff('day', DATE '2026-09-28', dt) // 7)::INT AS w, count(*)::INT AS n FROM post GROUP BY ALL""").df()
    cust, _ = pd.factorize(f.customer_id)
    f["home"], homes = pd.factorize(f.city + "|" + f.arm)           # a customer has one city and one arm
    out = []

    def count(mask, scope, value):
        """Buyers and repeat buyers per (city, arm, value) for all 36 week ranges."""
        s = f[mask]
        v, labels = pd.factorize(value[mask], sort=True)
        key = cust[mask] * len(labels) + v
        uniq, row = np.unique(key, return_inverse=True)
        grid = np.bincount(row * 8 + s.w.to_numpy(), weights=s.n, minlength=len(uniq) * 8).reshape(-1, 8)
        cum = np.concatenate([np.zeros((len(uniq), 1)), grid.cumsum(axis=1)], axis=1)
        cell = np.empty(len(uniq), int)
        cell[row] = s.home.to_numpy() * len(labels) + v
        size = len(homes) * len(labels)
        for a, b in RANGES:
            n = cum[:, b + 1] - cum[:, a]
            buy, rep = np.bincount(cell[n > 0], minlength=size), np.bincount(cell[n >= 2], minlength=size)
            i = np.flatnonzero(buy)
            out.append(pd.DataFrame(dict(scope=scope, value=labels[i % len(labels)], home=homes[i // len(labels)],
                                         w0=a + 1, w1=b + 1, buyers=buy[i], repeaters=rep[i])))

    every = pd.Series("All", index=f.index)
    for name, (lo, hi) in BANDS.items():
        m = ((f.hr >= lo) & (f.hr < hi)).to_numpy()
        count(m, name, every)
        count(m, name, f.store_id)
    count(np.ones(len(f), bool), "Hour", f.hr.astype(str).str.zfill(2))
    d = pd.concat(out, ignore_index=True)
    d[["city", "arm"]] = d.home.str.split("|", expand=True)
    return d[["scope", "value", "city", "arm", "w0", "w1", "buyers", "repeaters"]].sort_values(
        ["scope", "value", "city", "arm", "w0", "w1"], ignore_index=True)
