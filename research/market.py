"""Stock rule for the whole NSE market. Every setting was fixed before any result was seen.

Who can be bought   regular NSE shares with a year of history, price of Rs 20 or more, and at least Rs 10 crore
                    traded on a normal day over the past six months (so it could really be bought and sold)
"Potential"         above the 200-day average, ranked by 12-to-1-month return divided by one-year volatility
Entry               the close after month-end, only if one of 5 places is free
Size                1% of the account lost if the stop is hit, and never more than 20% in one stock
Exit                a stop 3 average daily ranges below entry, or 42 trading days (about 2 months)
Costs               0.3% on each side. Cash earns 5% a year.

The fair question is whether picking by "potential" beats picking liquid stocks at random with the same exits.
Known weakness: companies that were delisted are missing, which flatters every stock result.
"""
import io
import sys
import urllib.request
import numpy as np
import pandas as pd

PLACES, HOLD, RISK, CAP, STOP, FEE, CASH = 5, 42, 0.01, 0.20, 3.0, 0.003, 0.05
MIN_VALUE, MIN_PRICE = 1e8, 20.0
SPLIT = "2019-01-01"
LIST = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"


def symbols():
    req = urllib.request.Request(LIST, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/csv,*/*"})
    d = pd.read_csv(io.BytesIO(urllib.request.urlopen(req, timeout=60).read()))
    d.columns = [c.strip() for c in d.columns]
    d = d[d["SERIES"].str.strip() == "EQ"]
    return [s.strip() + ".NS" for s in d["SYMBOL"]]


def download(names):
    import yfinance as yf
    parts = {k: [] for k in ("Open", "High", "Low", "Close", "Volume")}
    for i in range(0, len(names), 80):
        x = yf.download(names[i:i + 80], start="2010-01-01", auto_adjust=True, progress=False, threads=8)
        if len(x):
            for k in parts:
                parts[k].append(x[k].dropna(axis=1, how="all").astype("float32"))
        print("downloaded", min(i + 80, len(names)), "of", len(names), flush=True)
    ix = yf.Ticker("^NSEI").history(start="2010-01-01", auto_adjust=False)["Close"].dropna()
    ix.index = ix.index.tz_localize(None).normalize()
    out = {}
    for k, v in parts.items():
        z = pd.concat(v, axis=1)
        z.index = pd.to_datetime(z.index).tz_localize(None).normalize()
        out[k] = z.loc[:, ~z.columns.duplicated()].reindex(ix.index)
    return out, ix


def prepare(o):
    c = o["Close"].where(o["Close"] > 0)
    pc = c.ffill(limit=5).shift(1)
    ret = c / pc - 1
    hi, lo = o["High"].where(o["High"] >= c, c), o["Low"].where((o["Low"] <= c) & (o["Low"] > 0), c)
    tr = np.maximum(hi - lo, np.maximum((hi - pc).abs(), (lo - pc).abs()))
    atr = tr.rolling(14, min_periods=12).mean()
    value = (c * o["Volume"]).rolling(126, min_periods=110).median()
    filled = c.ffill(limit=5)
    clean = (ret.abs() > 0.35).rolling(252, min_periods=1).sum() == 0     # bad splits and the like
    ok = (value >= MIN_VALUE) & (c >= MIN_PRICE) & filled.shift(252).notna() & clean & atr.notna()
    vol = ret.rolling(252, min_periods=200).std()
    score = (filled.shift(21) / filled.shift(252) - 1) / vol
    good = ok & (c > filled.rolling(200, min_periods=180).mean()) & score.notna()
    return dict(open=o["Open"].where(o["Open"] > 0, c).to_numpy(float), low=lo.to_numpy(float), close=c.to_numpy(float),
                atr=atr.to_numpy(float), ok=ok.to_numpy(), good=good.to_numpy(), score=score.to_numpy(float), ix=c.index)


def month_ends(ix):
    s = pd.Series(range(len(ix)), index=ix)
    return s.groupby([ix.year, ix.month]).last().to_numpy()[:-1]


def run(p, start, end, pick="rule", stop=True, seed=0, late=1):
    """Returns daily account value and the finished trades."""
    rng = np.random.default_rng(seed)
    first, last = p["ix"].searchsorted(pd.Timestamp(start)), p["ix"].searchsorted(pd.Timestamp(end), side="right") - 1
    signal_days = set(int(x) for x in month_ends(p["ix"]))
    cash, held, val, trades = 1.0, {}, np.ones(last - first + 1), []
    O, L, C = p["open"], p["low"], p["close"]

    def leave(j, px, d, why):
        nonlocal cash
        h = held.pop(j)
        cash += h["n"] * px * (1 - FEE)
        trades.append((h["d"], d, j, px * (1 - FEE) / (h["px"] * (1 + FEE)) - 1, h["n"] * (px * (1 - FEE) - h["px"] * (1 + FEE)), why))

    for d in range(first, last + 1):
        cash *= 1 + CASH / 252
        for j in list(held):
            h = held[j]
            if np.isnan(C[d, j]):
                if d - h["d"] > HOLD + 20:
                    leave(j, h["last"] * 0.5, d, "stopped trading")   # assume half is lost
                continue
            if C[d, j] / h["last"] > 1.5:
                leave(j, h["last"], d, "bad price")                    # no credit for an impossible jump
                continue
            if stop and L[d, j] <= h["stop"]:
                o = O[d, j] if not np.isnan(O[d, j]) else C[d, j]
                leave(j, min(o, h["stop"]), d, "stop")
                continue
            h["last"] = C[d, j]
            if d - h["d"] >= HOLD:
                leave(j, C[d, j], d, "time")
        if d - late in signal_days and len(held) < PLACES and d < last:
            s = d - late
            can = np.flatnonzero(p["good"][s] if pick == "rule" else p["ok"][s])
            can = [j for j in can if j not in held and not np.isnan(C[d, j])]
            order = sorted(can, key=lambda j: -p["score"][s, j]) if pick == "rule" else rng.permutation(can)
            total = cash + sum(h["n"] * h["last"] for h in held.values())
            for j in order[:PLACES - len(held)]:
                j, px, gap = int(j), C[d, j], STOP * p["atr"][s, j]
                if not 0 < gap < px:
                    continue
                spend = min(total * RISK / (gap / px), total * CAP, cash / (1 + FEE))
                held[j] = dict(n=spend / px, px=px, stop=px - gap, d=d, last=px)
                cash -= spend * (1 + FEE)
        val[d - first] = cash + sum(h["n"] * h["last"] for h in held.values())
    return pd.Series(val, p["ix"][first:last + 1]), pd.DataFrame(trades, columns=["buy", "sell", "stock", "ret", "gain", "why"])


def stats(v):
    y = (v.index[-1] - v.index[0]).days / 365.25
    return dict(yearly=v.iloc[-1] ** (1 / y) - 1, worst=(v / v.cummax().clip(lower=1) - 1).min())


def after_tax(v, t):
    """Rough: 20% of each financial year's net trading gain, losses carried forward, 30% on interest."""
    if t.empty:
        return np.nan
    day = v.index[0] + pd.to_timedelta(0)
    fy = pd.Series([(v.index[i] - pd.DateOffset(months=3)).year for i in (t.sell - t.attrs["first"])], t.index)
    carry = tax = 0.0
    for _, g in t.gain.groupby(fy):
        net = g.sum() - carry
        carry = max(-net, 0)
        tax += 0.2 * max(net, 0)
    interest = v.iloc[-1] - 1 - t.gain.sum()
    y = (v.index[-1] - v.index[0]).days / 365.25
    return (v.iloc[-1] - tax - 0.3 * max(interest, 0)) ** (1 / y) - 1


def report(p, ix):
    print("stocks with data", p["close"].shape[1], " days", len(p["ix"]), p["ix"][0].date(), p["ix"][-1].date())
    me = month_ends(p["ix"])
    n = pd.DataFrame({"tradable": p["ok"][me].sum(1), "potential": p["good"][me].sum(1)}, p["ix"][me])
    print(n.groupby(n.index.year).mean().round(0).astype(int).T.to_string())
    for name, a, z in (("EARLIER 2012-2018", "2012-01-02", "2018-12-31"), ("CHECK 2019 on", SPLIT, str(p["ix"][-1].date()))):
        rows = []
        for label, kw in (("Potential, with stop", {}), ("Potential, no stop", dict(stop=False))):
            v, t = run(p, a, z, **kw)
            t.attrs["first"] = p["ix"].searchsorted(pd.Timestamp(a))
            rows.append(dict(name=label, **stats(v), after_tax=after_tax(v, t), trades=len(t), won=(t.ret > 0).mean(), avg=t.ret.mean(),
                             avg_win=t.ret[t.ret > 0].mean(), avg_loss=t.ret[t.ret <= 0].mean(), worst_trade=t.ret.min(),
                             stopped=(t.why == "stop").mean(), odd=int(t.why.isin(["bad price", "stopped trading"]).sum())))
            if not kw:
                main = rows[-1]
        R = [run(p, a, z, pick="random", seed=s) for s in range(200)]
        S = pd.DataFrame([dict(**stats(v), won=(t.ret > 0).mean(), avg=t.ret.mean()) for v, t in R])
        rows.append(dict(name="Random picks, typical of 200", **S.median().to_dict()))
        i = ix[a:z] / ix[a:z].iloc[0]
        i = i * (1 + 0.012 / 252) ** np.arange(len(i))
        rows.append(dict(name="Hold the Nifty 50", **stats(i)))
        print("\n" + name + "\n" + pd.DataFrame(rows).round(4).to_string(index=False))
        print("the rule beat", f"{(S.yearly < main['yearly']).mean():.0%}", "of random accounts on return; random 5% to 95%:",
              S.yearly.quantile([.05, .95]).round(4).tolist())


def stress(p, ix, names):
    """Attempts to break the result. None of these is used to choose a setting."""
    global FEE
    end = str(p["ix"][-1].date())
    print("\nSTRESS, 2019 on")
    v, t = run(p, SPLIT, end)
    y = v.groupby(v.index.year).last()
    n = ix[SPLIT:].groupby(ix[SPLIT:].index.year).last()
    print("by year, rule:", (y / y.shift(1).fillna(1) - 1).round(3).to_dict())
    print("by year, Nifty without dividends:", (n / n.shift(1).fillna(ix[SPLIT:].iloc[0]) - 1).round(3).to_dict())
    g = t.gain.sort_values(ascending=False)
    print("share of all trading gain from best 5, 10, 20 trades:", [round(g.iloc[:k].sum() / g.sum(), 2) for k in (5, 10, 20)])
    b = t.loc[g.index[:12]]
    print("largest winners:", [(names[j], str(p["ix"][a].date()), round(x, 2)) for a, j, x in zip(b.buy, b.stock, b.ret)])
    base = FEE
    for fee in (0.006, 0.01):
        FEE = fee
        a, u = run(p, SPLIT, end)
        u.attrs["first"] = p["ix"].searchsorted(pd.Timestamp(SPLIT))
        print("cost each side", fee, {k: round(x, 3) for k, x in stats(a).items()}, "after tax", round(after_tax(a, u), 3))
    FEE = base
    print("bought later after month-end (days late, yearly, worst):",
          [(k, *[round(float(x), 3) for x in stats(run(p, SPLIT, end, late=k)[0]).values()]) for k in (2, 3, 5, 8, 10, 15)])
    print("same for 2012-2018:",
          [(k, *[round(float(x), 3) for x in stats(run(p, "2012-01-02", "2018-12-31", late=k)[0]).values()]) for k in (1, 2, 3, 5, 8, 10, 15)])
    bl = [t.ret.iloc[i:i + 10].to_numpy() for i in range(0, len(t), 10)]
    pick = np.random.default_rng(0).integers(0, len(bl), (4000, len(bl)))
    print("average trade, 90% range:", np.quantile([np.concatenate([bl[k] for k in q]).mean() for q in pick], [.05, .95]).round(4).tolist())


if __name__ == "__main__":
    names = symbols()
    print("listed shares", len(names))
    o, ix = download(names)
    if o["Close"].shape[1] < 0.8 * len(names):
        sys.exit(f"Stopped: prices for only {o['Close'].shape[1]} of {len(names)} shares")
    q = prepare(o)
    report(q, ix)
    stress(q, ix, list(o["Close"].columns))
