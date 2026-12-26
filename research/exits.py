"""Do both signs that held up in signs.py (near the 1-year high, top fifth for steady rise) work better together,
and which target and exit distance goes with them? The grid was fixed before any result was seen. Prints totals only.
If the target and the exit are touched on the same day, the exit counts. 0.3% cost a side, 42 trading days at most.
"""
import numpy as np
import pandas as pd
import market as m
import signs as g


def outcome(p, H, ix, s, j, stop_k, target):
    C, L, O = p["close"], p["low"], p["open"]
    e = C[s + 1, j]
    stop, goal = e - stop_k * p["atr"][s, j], e * (1 + target)
    last, out, day = e.copy(), np.full(len(j), np.nan), np.full(len(j), s + 1 + m.HOLD)
    for d in range(s + 2, s + 2 + m.HOLD):
        c = C[d, j]
        have = np.isnan(out) & ~np.isnan(c)
        o = np.where(np.isnan(O[d, j]), c, O[d, j])
        bad = have & (c / last > 1.5)
        st = have & ~bad & (L[d, j] <= stop)
        tg = have & ~bad & ~st & (H[d, j] >= goal)
        out[bad], day[bad] = last[bad], d
        out[st], day[st] = np.minimum(o, stop)[st], d
        out[tg], day[tg] = goal[tg], d
        ok = have & ~bad & ~st & ~tg
        last[ok] = c[ok]
    left = np.isnan(out)
    out[left] = last[left]
    dead = left & np.isnan(C[s + 2 + m.HOLD - m.DEAD:s + 2 + m.HOLD][:, j]).all(0)
    out[dead] *= 0.5
    i = ix.to_numpy()
    r = out * (1 - m.FEE) / (e * (1 + m.FEE)) - 1
    nifty = i[day] / i[s + 1] - 1 + 0.012 * (day - s - 1) / 252
    return pd.DataFrame(dict(s=s, j=j, ret=r, beat=r > nifty, won=r > 0, nifty=nifty, width=(e - stop) / e, end=day))


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < .95 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    H = o["High"].to_numpy(float)
    Q = g.signs(o, p, ix)
    both = Q["Within 5% of its 1-year high"] & Q["Top fifth for strong, steady rise"]
    me = [s for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])]
    cut = p["ix"].searchsorted(pd.Timestamp("2019-01-01"))
    for k in (3, 5):
        for target in (.10, .20, .30, 9):
            t = []
            for s in me:
                j = np.flatnonzero(p["ok"][s] & ~np.isnan(p["score"][s]) & ~np.isnan(p["close"][s + 1]) & (p["atr"][s] > 0) & (5 * p["atr"][s] < p["close"][s + 1]))
                if len(j) >= 30:
                    t.append(outcome(p, H, ix, s, j, k, target))
            t = pd.concat(t, ignore_index=True)
            f = both[t.s.to_numpy(), t.j.to_numpy()]
            for when, w in (("new", t.s >= cut - 1), ("old", t.s + 1 + m.HOLD < cut)):
                for who, x in (("BOTH", t[w & f]), ("ALL", t[w])):
                    lo = hi = 0
                    if who == "BOTH":
                        lo, hi = g.spread(t[w], f[w.to_numpy()], "ret")
                    print(f"EXIT {k} target {target if target < 1 else 'none'} {when} {who} won {100*x.won.mean():.1f} avg {100*x.ret.mean():.2f} mid {100*x.ret.median():.2f} beat {100*x.beat.mean():.1f} worst5 {100*x.ret.quantile(.05):.1f} n {len(x)} extra {100*lo:.2f} to {100*hi:.2f}")


if __name__ == "__main__":
    main()
