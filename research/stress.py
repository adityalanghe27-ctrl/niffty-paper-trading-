"""Attempts to break the result of exits.py: two signs, exit 5 average daily ranges away, target 20%, 42 trading days.

Fixed before any result was seen. The result is weakened if any of these happens in either period:
  1. fewer than two thirds of the years have a positive average
  2. the average is not above zero with costs doubled (0.6% a side)
  3. the average is not above zero when 1 trade in 100 loses half its money (companies that left the market are missing)
  4. the average over the Nifty 50 for the same days is not above zero, or its 90% range (six-month blocks) includes zero
  5. for the same money at risk, the wide exit earns less than the normal exit
  6. the average is not above zero without its best 5% of months
Prints totals only, never a company name.
"""
import numpy as np
import pandas as pd
import exits as x
import market as m
import signs as g


def block(t, col, n=2000):
    d = np.sort(t.s.unique())
    z = np.array([[q[col].sum(), len(q)] for q in (t[t.s.isin(d[i:i + 6])] for i in range(0, len(d), 6))], float)
    z = z[np.random.default_rng(0).integers(0, len(z), (n, len(z)))].sum(1)
    return 100 * np.quantile(z[:, 0] / z[:, 1], [.05, .95])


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
    T = {}
    for k in (3, 5):
        t = []
        for s in me:
            j = np.flatnonzero(p["ok"][s] & ~np.isnan(p["score"][s]) & ~np.isnan(p["close"][s + 1]) & (p["atr"][s] > 0) & (5 * p["atr"][s] < p["close"][s + 1]))
            if len(j) >= 30:
                t.append(x.outcome(p, H, ix, s, j, k, .20))
        t = pd.concat(t, ignore_index=True)
        t["both"] = both[t.s.to_numpy(), t.j.to_numpy()]
        t["over"] = t.ret - t.nifty
        t["risk"] = t.ret / t.width
        t["dear"] = (1 + t.ret) * (1 + m.FEE) / (1 - m.FEE) * .994 / 1.006 - 1
        t["year"] = p["ix"][t.s.to_numpy() + 1].year
        T[k] = t
    for k in (3, 5):
        for y, q in T[k][T[k].both].groupby("year"):
            z = T[k][T[k].year == y]
            print(f"YEAR {y} exit {k} won {100*q.won.mean():.1f} avg {100*q.ret.mean():.2f} over {100*q.over.mean():.2f} n {len(q)} | all won {100*z.won.mean():.1f} avg {100*z.ret.mean():.2f}")
        for when, w in (("new", T[k].s >= cut - 1), ("old", T[k].s + 1 + m.HOLD < cut)):
            for who, q in (("BOTH", T[k][w & T[k].both]), ("ALL", T[k][w])):
                a, b, c = block(q, "ret"), block(q, "over"), block(q, "risk")
                mo = q.groupby("s").ret.mean().sort_values()
                cutm = mo.index[:-max(1, round(.05 * len(mo)))]
                L = [f"{h*100:g}pc {100*((1-h)*q.ret.mean() - h*.5):.2f}" for h in (.005, .01, .02)]
                print(f"TEST exit {k} {when} {who} n {len(q)} months {len(mo)} won {100*q.won.mean():.1f} avg {100*q.ret.mean():.2f} ({a[0]:.2f} to {a[1]:.2f}) dear {100*q.dear.mean():.2f} lost {L} over {100*q.over.mean():.2f} ({b[0]:.2f} to {b[1]:.2f}) risk {100*q.risk.mean():.1f} ({c[0]:.1f} to {c[1]:.1f}) nobest {100*q[q.s.isin(cutm)].ret.mean():.2f} goodmonths {100*(mo > 0).mean():.0f} width {100*q.width.mean():.1f} worst5 {100*q.ret.quantile(.05):.1f} avgwin {100*q.ret[q.won].mean():.2f} avgloss {100*q.ret[~q.won].mean():.2f}")


if __name__ == "__main__":
    main()
