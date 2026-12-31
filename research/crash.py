"""Should the Leaders account skip shares that are crashing on the day of the list? Fixed on 31 December 2026 before any result was seen.

The question came from the first list, where 3 of 20 shares had just crashed, so it is tested on past prices only.
FELL   skip a share more than 25% below its highest close of the last 21 trading days
DAY    skip a share that fell 15% or more on any one of the last 10 trading days
A skipped share's place goes to the next in the ranking. Shares already owned follow the old rules.
A rule is ADOPTED only if, at hard costs, it earns more a year in BOTH periods and its deepest fall since 2012 is not worse.
If both qualify, the one with the better worst-period gain is taken. FELL at 20% and 30% is shown only to see if the number matters.
Also shown: what the skipped shares did over the next 21 days against the other leaders. Prints totals only, never a company name.
"""
import numpy as np
import pandas as pd
import market as m
import methods as z


def crashing(c, kind, limit):
    f = c.where(c > 0).ffill(limit=5)
    if kind == "FELL":
        return (f / f.rolling(21, min_periods=10).max() - 1 < -limit).to_numpy()
    return ((f / f.shift(1) - 1 <= -limit).rolling(10, min_periods=1).max() > 0).to_numpy()


def plan(score, me, skip=None):
    out = {}
    for s in me:
        o = [int(j) for j in np.argsort(-np.where(np.isnan(score[s]), -np.inf, score[s])) if not np.isnan(score[s, j])]
        out[s] = ([j for j in o if skip is None or not skip[s, j]][:20], set(o[:40]))
    return out


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < .95 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    q, days = z.clean(o) | {"atr": p["atr"]}, p["ix"]
    print("PRICES to", days[-1].date())
    score, _ = z.ranking(o, p, ix)
    me = [int(s) for s in m.month_ends(days) if s >= 260]
    skips = {"RULES NOW": None, "FELL": crashing(o["Close"], "FELL", .25), "DAY": crashing(o["Close"], "DAY", .15),
             "fell 20": crashing(o["Close"], "FELL", .20), "fell 30": crashing(o["Close"], "FELL", .30)}
    spans = {"2012-2018": ("2012-01-02", "2018-12-31"), "since 2019": ("2019-01-01", "2099-01-01"), "since 2012": ("2012-01-02", "2099-01-01")}
    R, base = {}, plan(score, me)
    for name, k in skips.items():
        W = plan(score, me, k)
        for w, (a, b) in spans.items():
            i, e = days.searchsorted(pd.Timestamp(a)), days.searchsorted(pd.Timestamp(b), side="right") - 1
            v, _, n = z.account(q, days, W, i, e, 20, z.COSTS["hard"], tax=0, good="3")
            R[name, w] = z.yearly(v), z.fall(v)
            print(f"RESULT {name} | {w} | a year {100*z.yearly(v):.2f} deepest fall {100*z.fall(v):.1f} sales {n}")
        if k is not None:
            x, y, mon = [], [], 0
            for s in me:
                if s + 22 < len(days) and days[s] >= pd.Timestamp("2012-01-01"):
                    r = {j: q["Last"][s + 22, j] / q["Last"][s + 1, j] - 1 for j in base[s][0]}
                    hit = [r[j] for j in r if k[s, j]]
                    x += hit
                    y += [r[j] for j in r if not k[s, j]]
                    mon += bool(hit)
            x, y = np.array(x), np.array(y)
            print(f"SKIPPED {name}: {len(x)} shares in {mon} months, next 21 days avg {100*x.mean():.1f} middle {100*np.median(x):.1f} | others {len(y)} avg {100*y.mean():.1f} middle {100*np.median(y):.1f}" if len(x) else f"SKIPPED {name}: none")
    ok = {}
    for name in ("FELL", "DAY"):
        g = [R[name, w][0] - R["RULES NOW", w][0] for w in ("2012-2018", "since 2019")]
        if min(g) > 0 and R[name, "since 2012"][1] >= R["RULES NOW", "since 2012"][1]:
            ok[name] = min(g)
        print(f"CHECK {name}: extra a year {100*g[0]:.2f} and {100*g[1]:.2f}")
    print("ADOPTED", max(ok, key=ok.get) if ok else "none")


if __name__ == "__main__":
    main()
