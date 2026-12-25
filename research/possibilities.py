"""Possibilities agent: what happened to past trades in strong rising stocks, by how calm or jumpy the price was.

Fixed before any result: the trade is the one in market.py. Only the "above, strong" group is used. Stocks are split
into calm, normal and jumpy by the width of the exit price, at the thirds of trades finished before 2019.
The five outcomes are shown for 2019 on, beside the same shares from before 2019, so a reader can see if they repeat.
Prints totals only, never stock names.
"""
import json
import numpy as np
import pandas as pd
import analysts as a
import market as m

EDGES = [-np.inf, -0.10, 0, 0.10, 0.25, np.inf]
NAMES = ["lost more than 10%", "lost up to 10%", "gained up to 10%", "gained 10% to 25%", "gained more than 25%"]


def shares(r):
    return (np.histogram(r, EDGES)[0] / len(r)).round(4).tolist()


def spread(t, mask, col, n=2000):
    d = np.sort(t.s.unique())
    x = np.array([[q[col][mask[q.index]].sum(), mask[q.index].sum()] for q in (t[t.s.isin(d[i:i + 6])] for i in range(0, len(d), 6))], float)
    z = x[np.random.default_rng(0).integers(0, len(x), (n, len(x)))].sum(1)
    return np.quantile(z[:, 0] / np.maximum(z[:, 1], 1), [.05, .95]).round(4).tolist()


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < 0.8 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    me = [s for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])]
    t = pd.concat([a.trades(p, ix, s) for s in me])
    t = t[t.g == 0].reset_index(drop=True)
    cut = p["ix"].searchsorted(pd.Timestamp("2019-01-01"))
    old, new = t[t.s + 1 + m.HOLD < cut], t[t.s >= cut - 1].reset_index(drop=True)
    e1, e2 = old.width.quantile([1 / 3, 2 / 3])
    up = (ix > ix.rolling(200).mean()).to_numpy()
    out = dict(edges=[round(e1, 4), round(e2, 4)], outcomes=NAMES, bands=[], market=[])

    def row(name, d, x, mask):
        return dict(name=name, n=len(x), n_old=len(d), shares=shares(x.ret), shares_old=shares(d.ret), won=round(x.won.mean(), 4), won_range=spread(new, mask, "won"),
                    won_old=round(d.won.mean(), 4), beat=round(x.beat.mean(), 4), stop=round(x.stop.mean(), 4), avg=round(x.ret.mean(), 4), avg_old=round(d.ret.mean(), 4),
                    middle=round(x.ret.median(), 4), bad=round(x.ret.quantile(.05), 4), good=round(x.ret.quantile(.95), 4), worst=round(x.ret.min(), 4))
    for name, lo, hi in (("calm", 0, e1), ("normal", e1, e2), ("jumpy", e2, 9)):
        f = lambda q: (q.width > lo) & (q.width <= hi)
        out["bands"].append(row(name, old[f(old)], new[f(new)], f(new)))
    for name, v in (("Nifty above its 200-day average", True), ("Nifty below its 200-day average", False)):
        f = lambda q: pd.Series(up[q.s.to_numpy()] == v, q.index)
        out["market"].append(row(name, old[f(old)], new[f(new)], f(new)))
    print("RESULT " + json.dumps(out))


if __name__ == "__main__":
    main()
