"""Which signs, known on the day before buying, came before more winning trades?

Same trade as analysts.py: buy at the next close after a month ends, exit 3 average daily ranges below, or sell after
42 trading days, 0.3% cost a side. Signs were fixed before any result was seen. Prints totals only, never a company name.
A sign is called better only if it beat all stocks in BOTH periods on wins and on average result, and the 90% range of
its extra wins from 2019 on stays above zero.
"""
import numpy as np
import pandas as pd
import analysts as a
import market as m


def signs(o, p, ix):
    c = o["Close"].where(o["Close"] > 0).ffill(limit=5)
    v = c * o["Volume"]
    ret = c.pct_change(fill_method=None)
    vol = ret.rolling(252, min_periods=200).std()
    ok = pd.DataFrame(p["ok"], c.index, c.columns)
    rank = lambda x: x.where(ok).rank(axis=1, pct=True)
    near = c / c.rolling(252, min_periods=200).max()
    mom = (rank((c / c.shift(126) - 1) / vol) + rank((c / c.shift(252) - 1) / vol)) / 2
    month = c / c.shift(21) - 1
    above = c > c.rolling(200, min_periods=180).mean()
    wide = (above & ok).sum(axis=1) / ok.sum(axis=1).clip(lower=1)
    up = ix > ix.rolling(200).mean()
    all_days = lambda s: pd.DataFrame(np.repeat(s.to_numpy()[:, None], c.shape[1], 1), c.index, c.columns)
    busy = v.rolling(10).mean() / v.rolling(126, min_periods=110).median()
    jump = ((ret >= .07) & (v > 2 * v.rolling(126, min_periods=110).median())).rolling(10).max() > 0
    drop = ((ret <= -.07) & (v > 2 * v.rolling(126, min_periods=110).median())).rolling(10).max() > 0
    top, calm = mom >= mom.where(ok).quantile(.8, axis=1).to_numpy()[:, None], rank(vol) <= 1 / 3
    q = {
        "Within 5% of its 1-year high": near >= .95,
        "More than 20% below its 1-year high": near < .80,
        "Top fifth for strong, steady rise": top,
        "Calm share, lowest third for price swings": calm,
        "Nifty 50 above its 200-day average": all_days(up),
        "Nifty 50 below its 200-day average": all_days(~up),
        "Most shares rising, over 60% above their average": all_days(wide > .6),
        "Rose more than 20% in the last month": month > .20,
        "Fell 0-10% in the last month, still above its average": (month <= 0) & (month > -.10) & above,
        "Big jump on heavy trading in the last 10 days": jump & ~drop,
        "Strong rise, near high, Nifty healthy": top & (near >= .95) & all_days(up),
        "Strong rise, near high, Nifty healthy, no 20% spike": top & (near >= .95) & all_days(up) & (month <= .20),
        "Strong rise, near high, Nifty healthy, calm": top & (near >= .95) & all_days(up) & calm,
    }
    return {k: x.fillna(False).to_numpy(bool) for k, x in q.items()}


def spread(t, mask, col, n=2000):
    d = np.sort(t.s.unique())
    x = []
    for i in range(0, len(d), 6):
        w = t.s.isin(d[i:i + 6]).to_numpy()
        x.append([t.loc[w & mask, col].sum(), (w & mask).sum(), t.loc[w, col].sum(), w.sum()])
    x = np.array(x, float)
    z = x[np.random.default_rng(0).integers(0, len(x), (n, len(x)))].sum(1)
    return np.quantile(z[:, 0] / np.maximum(z[:, 1], 1) - z[:, 2] / z[:, 3], [.05, .95])


def main():
    names = m.symbols()
    o, ix = m.download(names)
    got = o["Close"].shape[1]
    if got < .95 * len(names):
        raise SystemExit(f"Stopped: prices for only {got} of {len(names)} shares")
    p = m.prepare(o)
    Q = signs(o, p, ix)
    me = [s for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])]
    t = pd.concat([a.trades(p, ix, s) for s in me], ignore_index=True)
    t["day"] = t.s
    cut = p["ix"].searchsorted(pd.Timestamp("2019-01-01"))
    old, new = t[t.s + 1 + m.HOLD < cut], t[t.s >= cut - 1]
    base = {k: (x.won.mean(), x.ret.mean(), x.beat.mean(), len(x)) for k, x in (("old", old), ("new", new))}
    print("ALL new won %.1f avg %.2f beat %.1f n %d | old won %.1f avg %.2f beat %.1f n %d" % (*[100 * v for v in base["new"][:3]], base["new"][3], *[100 * v for v in base["old"][:3]], base["old"][3]))
    for k, x in Q.items():
        f = lambda z: x[z.s.to_numpy(), z.j.to_numpy()]
        mo, mn = f(old), f(new)
        A, B = old[mo], new[mn]
        if len(A) < 100 or len(B) < 100:
            print(k, "| too few", len(A), len(B))
            continue
        lo, hi = spread(new, mn, "won")
        r1, r2 = spread(new, mn, "ret")
        good = A.won.mean() > old.won.mean() and A.ret.mean() > old.ret.mean() and B.won.mean() > new.won.mean() and B.ret.mean() > new.ret.mean() and lo > 0
        bad = A.won.mean() < old.won.mean() and A.ret.mean() < old.ret.mean() and B.won.mean() < new.won.mean() and B.ret.mean() < new.ret.mean() and hi < 0
        print(f"{k} | new won {100*B.won.mean():.1f} avg {100*B.ret.mean():.2f} beat {100*B.beat.mean():.1f} n {len(B)} months {B.s.nunique()} | old won {100*A.won.mean():.1f} avg {100*A.ret.mean():.2f} beat {100*A.beat.mean():.1f} n {len(A)} | extra wins {100*lo:.1f} to {100*hi:.1f}, extra result {100*r1:.2f} to {100*r2:.2f} | {'BETTER' if good else 'WORSE' if bad else 'unclear'}")


if __name__ == "__main__":
    main()
