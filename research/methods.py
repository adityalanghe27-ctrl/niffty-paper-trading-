"""Which method is best after costs and tax? Five methods as whole accounts, all fixed before any result was seen.

OLD        two signs (within 5% of the 1-year high, top fifth for steady rise), 10 best a month, exit 5 average ranges, target 20%, 42 days
NO EXITS   the same shares, simply held 42 days (published work: exits and targets add trading and often cut momentum profits)
LEADERS    200 most traded shares, ranked by 6 and 12 month rise divided by price swings (like the Nifty200 Momentum 30 index).
           Buy the top 20, look again every month, sell a share only when it leaves the top 40
SLOW       LEADERS, but looked at only every six months
SAFE       LEADERS, but all in cash while the Nifty 50 is below its 200-day average at a month end
Yardsticks: Nifty 50 with about 1.2% a year dividends, and EQUAL: all 200 most traded shares, refreshed every six months. EQUAL has the
same missing delisted companies, so beating it is the fairer sign of skill.
Costs: 0.3% a side, plus 0.25% worse prices on both sides (normal) or 0.5% worse buying and 1% worse selling (hard). Cash earns 5%.
Tax: 20% of each year's net realised gain, losses carried forward. Yardstick Nifty pays none until sold, shown before tax.

Added later, when the owner asked for trades of one month (three ways to do it, fixed before their results were seen):
RENEW      LEADERS top 20 each month: every trade ends after a month, and is renewed without selling only if the share is still in the top 20
SELL ALL   the same, but everything is really sold and bought again each month
NO REPEAT  the same, but a share just sold is not bought again the next month

Added after that, for the owner's rule "keep a good trade 2 to 3 months, otherwise sell after 1 month" (fixed before seeing results).
Good = still in the top 40 at the monthly look. At the third monthly look:
GOOD 3     it ends, but goes on as a new trade without selling if it is in the top 20 again
GOOD STOP  it is always sold, and not bought back that month
GOOD GAIN  GOOD 3, but good also means that the price is above the buying price

CHOSEN     best worst-period result among methods that, at HARD costs and before tax, beat BOTH yardsticks in BOTH periods.
PROVEN     only if also the 90% range (six-month blocks) of its lead over the Nifty since 2012 is above zero.
If none qualifies, no method is chosen. LEADERS with 10 and 30 shares is run only to see if the result depends on the number 20.
Prints totals only, never a company name.
"""
import numpy as np
import pandas as pd
import market as m
import signs as g

COSTS = {"normal": (.0025, .0025), "hard": (.005, .01)}
TAX, DIV, DEAD = .20, .012, 20


def clean(o):
    """Prices with impossible one-day rises (over 50%) taken out, so that nobody earns them."""
    c = o["Close"].where(o["Close"] > 0)
    f = c.ffill()
    r = f / f.shift(1)
    k = (1 / r.where(r > 1.5, np.nan)).fillna(1).cumprod()
    return {x: (o[x] * k).to_numpy(float) for x in ("Open", "High", "Low")} | {"Close": (c * k).to_numpy(float), "Last": (f * k).to_numpy(float)}


def account(q, ix, plan, first, last, slots, slip, hold=None, stop=None, target=None, tax=TAX, good=None):
    """Daily account value. plan[s] = (shares to buy in order, shares allowed to stay) from day s, traded at the close of s + 1."""
    O, H, L, C, P = (q[k] for k in ("Open", "High", "Low", "Close", "Last"))
    inn, out = (1 + slip[0]) * (1 + m.FEE), (1 - slip[1]) * (1 - m.FEE)
    cash, held, val, traded, year, carry, n = 1., {}, [], 0., 0., 0., 0
    looks = {}       # monthly looks since a trade began, used only by the "good" rules

    def stays(j, d, buy, stay):
        if not good:
            return j in stay
        looks[j] = looks.get(j, 0) + 1
        if looks[j] >= 3:
            if good != "STOP" and j in buy:
                looks[j] = 0
                held[j][2] = P[d, j]            # a new trade starts at today's price
                return True
            return False
        return j in stay and (good != "GAIN" or P[d, j] > held[j][2])

    seen = np.where(np.isnan(C), -1, np.arange(len(C))[:, None])
    seen = np.maximum.accumulate(seen, 0)

    def sell(j, net):
        nonlocal cash, year, traded, n
        h = held.pop(j)
        looks.pop(j, None)
        cash += h[0] * net
        traded += h[0] * net
        year += h[0] * net - h[1]
        n += 1

    for d in range(first, last + 1):
        cash *= 1 + m.CASH / 252
        for j in list(held):
            u, paid, e, day, sp = held[j]
            if d - seen[d, j] > DEAD:
                sell(j, P[d, j] * .5)
            elif np.isnan(C[d, j]):
                continue
            elif stop and L[d, j] <= sp:
                sell(j, min(sp, O[d, j] if O[d, j] > 0 else C[d, j]) * out)
            elif target and H[d, j] >= e * (1 + target):
                sell(j, e * (1 + target) * (1 - m.FEE))
            elif hold and d - day >= hold:
                sell(j, C[d, j] * out)
        if d - 1 in plan and d < last:
            buy, stay = plan[d - 1]
            if stay is not None:
                gone = [j for j in list(held) if not np.isnan(C[d, j]) and not stays(j, d, buy, stay)]
                for j in gone:
                    sell(j, C[d, j] * out)
                if good == "STOP":
                    buy = [j for j in buy if j not in gone]
            total = cash + sum(h[0] * P[d, j] for j, h in held.items())
            for j in buy:
                if len(held) >= slots:
                    break
                if j in held or not C[d, j] > 0:
                    continue
                x = min(total / slots, cash)
                if x < total / slots * .25:
                    break
                cash -= x
                traded += x
                held[j] = [x / (C[d, j] * inn), x, C[d, j], d, C[d, j] - stop * q["atr"][d - 1, j] if stop else 0]
        if d == last or ix[d].year != ix[d + 1].year:
            if tax:
                gain = year + carry
                cash -= max(gain, 0) * tax       # may dip below zero for a moment: the next sales refill it
                carry = min(gain, 0)
            year = 0.
        val.append(cash + sum(h[0] * P[d, j] for j, h in held.items()))
    return pd.Series(val, ix[first:last + 1]), traded / np.mean(val) / 2 / (len(val) / 252), n


def ranking(o, p, ix):
    """Score of every share on every day, only for the 200 most traded, and which shares those are."""
    c = o["Close"].where(o["Close"] > 0).ffill(limit=5)
    val = (c * o["Volume"]).rolling(126, min_periods=110).median().where(pd.DataFrame(p["ok"], c.index, c.columns))
    big = (val.rank(axis=1, ascending=False) <= 200).to_numpy()
    vol = c.pct_change(fill_method=None).rolling(252, min_periods=200).std()
    z = 0
    for k in (126, 252):
        x = ((c.shift(21) / c.shift(k + 21 if k == 126 else k) - 1) / vol).where(big)
        z = z + x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1), axis=0)
    return z.to_numpy(), big


def plans(o, p, ix):
    z, big = ranking(o, p, ix)
    Q = g.signs(o, p, ix)
    both = Q["Within 5% of its 1-year high"] & Q["Top fifth for strong, steady rise"] & p["ok"] & ~np.isnan(p["score"])
    up = (ix > ix.rolling(200).mean()).to_numpy()
    me = [int(s) for s in m.month_ends(p["ix"]) if s >= 260]
    order = lambda s: [int(j) for j in np.argsort(-np.where(np.isnan(z[s]), -np.inf, z[s])) if not np.isnan(z[s, j])]
    six = [s for s in me if p["ix"][s].month in (6, 12)]
    two = {s: ([int(j) for j in np.argsort(-np.where(both[s], p["score"][s], -np.inf)) if both[s, j]][:10], None) for s in me}
    lead = lambda n, days: {s: (order(s)[:n], set(order(s)[:2 * n])) for s in days}
    every = {s: ([int(j) for j in np.flatnonzero(big[s])], set(np.flatnonzero(big[s]).tolist())) for s in six}
    fresh, before = {}, set()
    for s in me:
        t = [j for j in order(s) if j not in before][:20]
        fresh[s], before = (t, set()), set(t)
    safe = {s: (v if up[s] else ([], set())) for s, v in lead(20, me).items()}
    return {"OLD": (two, dict(slots=20, hold=m.HOLD, stop=5, target=.20)), "NO EXITS": (two, dict(slots=20, hold=m.HOLD)),
            "LEADERS": (lead(20, me), dict(slots=20)), "SLOW": (lead(20, six), dict(slots=20)), "SAFE": (safe, dict(slots=20)),
            "RENEW": ({s: (order(s)[:20], set(order(s)[:20])) for s in me}, dict(slots=20)),
            "SELL ALL": ({s: (order(s)[:20], set()) for s in me}, dict(slots=20)), "NO REPEAT": (fresh, dict(slots=20)),
            "GOOD 3": (lead(20, me), dict(slots=20, good="3")), "GOOD STOP": (lead(20, me), dict(slots=20, good="STOP")),
            "GOOD GAIN": (lead(20, me), dict(slots=20, good="GAIN")), "EQUAL": (every, dict(slots=200)), "leaders 10": (lead(10, me), dict(slots=10)), "leaders 30": (lead(30, me), dict(slots=30))}


yearly = lambda v: (v.iloc[-1] / v.iloc[0]) ** (252 / (len(v) - 1)) - 1
fall = lambda v: (v / v.cummax() - 1).min()
months = lambda v: np.log(v.groupby([v.index.year, v.index.month]).last()).diff().dropna()


def lead_range(a, b, n=2000):
    d = (months(a) - months(b)).to_numpy()
    z = np.array([[x.sum(), len(x)] for x in (d[i:i + 6] for i in range(0, len(d), 6))])
    z = z[np.random.default_rng(0).integers(0, len(z), (n, len(z)))].sum(1)
    return 12 * np.quantile(z[:, 0] / z[:, 1], [.05, .95])


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < .95 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    q = clean(o) | {"atr": p["atr"]}
    days = p["ix"]
    print("PRICES to", days[-1].date())
    nifty = ix * (1 + DIV) ** (np.arange(len(ix)) / 252)
    spans = {"2012-2018": ("2012-01-02", "2018-12-31"), "since 2019": ("2019-01-01", "2099-01-01"), "since 2012": ("2012-01-02", "2099-01-01")}
    W = plans(o, p, ix)
    R = {}
    for w, (a, z) in spans.items():
        i, k = days.searchsorted(pd.Timestamp(a)), days.searchsorted(pd.Timestamp(z), side="right") - 1
        b = nifty.iloc[i:k + 1]
        print(f"RESULT {w} | NIFTY 50 | a year {100*yearly(b):.1f} deepest fall {100*fall(b):.0f}")
        for name, (plan, kw) in W.items():
            for cost, slip in COSTS.items():
                v, turn, n = account(q, days, plan, i, k, slip=slip, tax=0, **kw)
                t = account(q, days, plan, i, k, slip=slip, **kw)[0]
                lo, hi = lead_range(v, b)
                R[w, name, cost] = yearly(v), lo
                print(f"RESULT {w} | {name} | {cost} | a year {100*yearly(v):.1f} after tax {100*yearly(t):.1f} deepest fall {100*fall(v):.0f} lead over Nifty {100*lo:.1f} to {100*hi:.1f} turnover {turn:.1f}x sales {n}")
        R[w, "NIFTY"] = yearly(b)
        if w == "since 2012":            # added after the first result, only to describe it: changes no choice
            by = pd.DataFrame({"NIFTY": b} | {n: account(q, days, W[n][0], i, k, slip=COSTS["hard"], tax=0, **W[n][1])[0] for n in ("EQUAL", "LEADERS", "RENEW", "GOOD 3", "GOOD STOP", "GOOD GAIN", "OLD")})
            y = by.groupby(by.index.year).last()
            y = y / y.shift(1).fillna(by.iloc[0]) - 1
            for t, x in y.iterrows():
                print("YEAR", t, " ".join(f"{n} {100*u:.0f}" for n, u in x.items()))
            under = (by["LEADERS"] / by["NIFTY"]).pipe(lambda r: r / r.cummax() - 1)
            print(f"BEHIND LEADERS fell behind the Nifty by up to {100*under.min():.0f}, lowest on {under.idxmin().date()}, now {100*under.iloc[-1]:.0f} from its best point")
            v = by["LEADERS"]
            print(f"FALL LEADERS lowest on {(v / v.cummax()).idxmin().date()}, top before it {v[:(v / v.cummax()).idxmin()].idxmax().date()}")
    good = {}
    for name in ("OLD", "NO EXITS", "LEADERS", "SLOW", "SAFE", "RENEW", "SELL ALL", "NO REPEAT", "GOOD 3", "GOOD STOP", "GOOD GAIN"):
        lead = [R[w, name, "hard"][0] - max(R[w, "NIFTY"], R[w, "EQUAL", "hard"][0]) for w in ("2012-2018", "since 2019")]
        print(f"CHECK {name}: lead over the better yardstick at hard costs {100*lead[0]:.1f} and {100*lead[1]:.1f}")
        if min(lead) > 0:
            good[name] = min(R[w, name, "hard"][0] for w in ("2012-2018", "since 2019"))
    if not good:
        return print("CHOSEN none")
    best = max(good, key=good.get)
    print("CHOSEN", best, "| PROVEN" if R["since 2012", best, "hard"][1] > 0 else "| NOT PROVEN")


if __name__ == "__main__":
    main()
