"""Entry check: for a buy with a chosen exit price below and target above, how often did past trades reach the target first?

Bought at the close after each month-end since 2019, in every share that trades enough. Held at most 42 trading days, 0.3% cost
a side. If the exit and the target are both touched on one day, the exit counts, because the order is not known.
Split by calm, normal and jumpy (same limits as possibilities.py) and by strong rising stocks against all others.
Prints totals only, never stock names.
"""
import json
import numpy as np
import pandas as pd
import analysts as a
import market as m

STOPS = [3, 5, 8, 10, 15, 20]
TARGETS = [5, 10, 15, 20, 30, 50]
EDGES = (0.0812, 0.1087)


def measure(p, high, s):
    """One row per stock, exit and target: 1 target first, -1 exit first, 0 neither, with the return after costs."""
    g = a.groups(p, s)
    C, L, O = p["close"], p["low"], p["open"]
    j = np.flatnonzero((g >= 0) & ~np.isnan(C[s + 1]) & (p["atr"][s] > 0))
    e = C[s + 1, j]
    w = m.STOP * p["atr"][s, j] / e
    band = np.where(w <= EDGES[0], 0, np.where(w <= EDGES[1], 1, 2))
    days = slice(s + 2, s + 2 + m.HOLD)
    c = pd.DataFrame(C[days][:, j]).ffill().fillna(pd.Series(e)).to_numpy()
    prev = np.vstack([e, c[:-1]])
    ok = ~np.isnan(C[days][:, j]) & (c / prev < 1.5)
    broken = (c / prev >= 1.5).any(0)                     # impossible jump: leave the trade out
    lo, hi, op = (np.where(ok, x[days][:, j], c) for x in (L, high, O))
    op = np.where(np.isnan(op), c, op)
    hi = np.where(np.isnan(hi), c, np.maximum(hi, c))
    never = m.HOLD + 1
    dead = np.isnan(C[days][-m.DEAD:, j]).all(0)          # stopped trading: assume half is lost
    first = lambda hit: np.where(hit.any(0), hit.argmax(0), never)
    k = np.arange(len(j))
    out = []
    ds = {x: first(lo <= e * (1 - x / 100)) for x in STOPS}
    dt = {x: first(hi >= e * (1 + x / 100)) for x in TARGETS}
    for x in STOPS:
        for y in TARGETS:
            stop, tgt = ds[x] <= dt[y], dt[y] < ds[x]
            stop &= ds[x] < never
            px = c[-1].copy()
            px[stop] = np.minimum(op[np.minimum(ds[x], m.HOLD - 1), k], e * (1 - x / 100))[stop]
            px[tgt] = (e * (1 + y / 100))[tgt]            # no credit for opening above the target
            px = np.where(dead & ~stop & ~tgt, px * 0.5, px)
            r = px * (1 - m.FEE) / (e * (1 + m.FEE)) - 1
            out.append(pd.DataFrame(dict(s=s, band=band, strong=g[j] == 0, x=x, y=y, res=np.where(tgt, 1, np.where(stop, -1, 0)), ret=r))[~broken])
    return pd.concat(out)


def table(p, high, days):
    parts = []
    for s in days:
        q = measure(p, high, s)
        q["target"], q["stop"], q["won"] = q.res == 1, q.res == -1, q.ret > 0
        parts.append(q.groupby(["x", "y", "band", "strong"]).agg(n=("ret", "size"), target=("target", "sum"), stop=("stop", "sum"), won=("won", "sum"), total=("ret", "sum")))
    t = pd.concat(parts).groupby(level=[0, 1, 2, 3]).sum()
    return {f"{x}|{y}|{b}|{int(z)}": [int(r.n)] + [round(float(v / r.n), 4) for v in (r.target, r.stop, r.won, r.total)] for (x, y, b, z), r in t.iterrows()}


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < 0.8 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    cut = p["ix"].searchsorted(pd.Timestamp("2019-01-01"))
    me = [int(s) for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])]
    high = o["High"].to_numpy(float)
    out = dict(prices=str(p["ix"][-1].date()), stops=STOPS, targets=TARGETS, edges=EDGES, since2019=table(p, high, [s for s in me if s >= cut - 1]),
               before=table(p, high, [s for s in me if s + 1 + m.HOLD < cut]))
    print("RESULT " + json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main()
