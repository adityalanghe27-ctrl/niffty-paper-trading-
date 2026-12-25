"""Two analysts for every NSE share that trades enough to buy and sell. No AI writes any number here.

Research analyst    company facts from stock_report.py, each with a date, or the reason it is missing,
                    plus flags from fixed limits.
Trade odds analyst  what happened to past trades that looked the same. The trade is the one in market.py:
                    buy at the next close, stop 3 average daily ranges below, sell within 42 trading days, 0.3% cost a side.
                    Six groups, fixed in advance: above or below the 200-day average, crossed with thirds of the
                    potential score. Odds shown are from 2019 on. The years to 2018 are used to see if they repeat.
Output is encrypted, because this project is public.
"""
import base64
import gzip
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
import market as m
import stock_report as sr

GROUPS = [f"{a}, {b}" for a in ("above", "below") for b in ("strong", "middle", "weak")]


def groups(p, s):
    """Group number of every stock on day s, or -1."""
    use = p["ok"][s] & ~np.isnan(p["score"][s])
    g = np.full(use.shape, -1)
    if use.sum() >= 30:
        r = pd.Series(np.where(use, p["score"][s], np.nan)).rank(pct=True).to_numpy()
        third = np.where(r > 2 / 3, 0, np.where(r > 1 / 3, 1, 2))
        g[use] = (np.where(p["good"][s], 0, 3) + third)[use]
    return g


def trades(p, ix, s):
    """Result of buying every grouped stock after day s."""
    C, L, O = p["close"], p["low"], p["open"]
    g = groups(p, s)
    j = np.flatnonzero((g >= 0) & ~np.isnan(C[s + 1]) & (p["atr"][s] > 0) & (m.STOP * p["atr"][s] < C[s + 1]))
    e = C[s + 1, j]
    stop, last, out, day = e - m.STOP * p["atr"][s, j], e.copy(), np.full(len(j), np.nan), np.full(len(j), s + 1 + m.HOLD)
    hit = np.zeros(len(j), bool)
    for d in range(s + 2, s + 2 + m.HOLD):
        c, live = C[d, j], np.isnan(out)
        have = live & ~np.isnan(c)
        bad = have & (c / last > 1.5)
        st = have & ~bad & (L[d, j] <= stop)
        o = np.where(np.isnan(O[d, j]), c, O[d, j])
        out[bad], day[bad] = last[bad], d
        out[st], day[st], hit[st] = np.minimum(o, stop)[st], d, True
        ok = have & ~bad & ~st
        last[ok] = c[ok]
    left = np.isnan(out)
    out[left] = last[left]
    dead = left & np.isnan(C[s + 2 + m.HOLD - m.DEAD:s + 2 + m.HOLD][:, j]).all(0)
    out[dead] *= 0.5                          # stopped trading: assume half is lost, as in market.py
    i = ix.to_numpy()
    nifty = i[day] / i[s + 1] - 1 + 0.012 * (day - s - 1) / 252
    r = out * (1 - m.FEE) / (e * (1 + m.FEE)) - 1
    return pd.DataFrame(dict(s=s, j=j, g=g[j], ret=r, beat=r > nifty, won=r > 0, stop=hit, width=(e - stop) / e))


def gap(t, col, k, n=2000):
    """90% range for this group's rate minus the rate of all stocks, from six-month blocks."""
    d = np.sort(t.s.unique())
    x = np.array([[q.loc[q.g == k, col].sum(), (q.g == k).sum(), q[col].sum(), len(q)] for q in
                  (t[t.s.isin(d[i:i + 6])] for i in range(0, len(d), 6))], float)
    z = x[np.random.default_rng(0).integers(0, len(x), (n, len(x)))].sum(1)
    return np.quantile(z[:, 0] / np.maximum(z[:, 1], 1) - z[:, 2] / z[:, 3], [.05, .95])


def odds(p, ix):
    me = [s for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])]
    t = pd.concat([trades(p, ix, s) for s in me])
    cut = p["ix"].searchsorted(pd.Timestamp("2019-01-01"))
    old, new = t[t.s + 1 + m.HOLD < cut], t[t.s >= cut - 1]
    rows = []
    for k, name in enumerate(GROUPS):
        a, b = old[old.g == k], new[new.g == k]
        lo, hi = gap(new, "won", k)
        lo2, hi2 = gap(new, "beat", k)
        clear = bool(lo > 0 and lo2 > 0 and a.won.mean() > old.won.mean() and a.beat.mean() > old.beat.mean())
        poor = bool(hi < 0 and hi2 < 0 and a.won.mean() < old.won.mean() and a.beat.mean() < old.beat.mean())
        rows.append(dict(name=name, n=len(b), won=b.won.mean(), beat=b.beat.mean(), stop=b.stop.mean(), avg=b.ret.mean(),
                         gain=b.ret[b.won].mean(), loss=b.ret[~b.won].mean(), bad=b.ret.quantile(.05), won_old=a.won.mean(),
                         beat_old=a.beat.mean(), n_old=len(a), gap=[lo, hi], gap_beat=[lo2, hi2], verdict="better" if clear else "worse" if poor else "unclear"))
    base = dict(n=len(new), won=new.won.mean(), beat=new.beat.mean(), avg=new.ret.mean(), won_old=old.won.mean(), beat_old=old.beat.mean(), n_old=len(old))
    return rows, base


def flags(f):
    """Plain statements from fixed limits. A missing figure gives no flag."""
    v = {k: x["value"] for k, x in f.items()}
    good, bad = [], []

    def test(name, ok, yes, no_if=None, no=None):
        x = v.get(name)
        if x is None:
            return
        if ok(x):
            good.append(yes)
        elif no_if and no_if(x):
            bad.append(no)
    test("Net profit", lambda x: False, "", lambda x: x < 0, "Made a loss in the latest year")
    test("Net profit growth", lambda x: x >= 10, "Profit grew 10% or more", lambda x: x < 0, "Profit fell")
    test("Revenue growth", lambda x: x >= 10, "Revenue grew 10% or more", lambda x: x < 0, "Revenue fell")
    test("Return on equity", lambda x: x >= 15, "Earns 15% or more on shareholders' money", lambda x: x < 5, "Earns under 5% on shareholders' money")
    test("Debt to equity", lambda x: x <= 0.5, "Low debt", lambda x: x > 1.5, "High debt")
    test("Price to earnings, last 4 quarters", lambda x: False, "", lambda x: x > 60, "Price is over 60 times yearly profit")
    test("Volatility, 1 year", lambda x: False, "", lambda x: x > 50, "Price swings a lot")
    return good, bad


def research(yf, symbol, bench):
    for n in range(3):
        try:
            return sr.build(symbol, yf, bench=bench)
        except (Exception, SystemExit) as e:
            err = type(e).__name__
            time.sleep(15 * (n + 1))
    return err


def seal(data, cert):
    z = gzip.compress(json.dumps(data, allow_nan=False, separators=(",", ":")).encode())
    r = subprocess.run(["openssl", "smime", "-encrypt", "-binary", "-aes256", "-outform", "DER", str(cert)], input=z, capture_output=True, check=True)
    return base64.b64encode(r.stdout).decode()


def tidy(x):
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [tidy(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), 4) if np.isfinite(x) else None
    return x.item() if isinstance(x, np.generic) else x


def main():
    import yfinance as yf
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < 0.8 * len(names):
        sys.exit("Stopped: too many prices are missing")
    p, cols = m.prepare(o), list(o["Close"].columns)
    table, base = odds(p, ix)
    print(pd.DataFrame(table).drop(columns=["gap", "gap_beat"]).round(3).to_string(index=False))
    for r in table:
        print(r["name"], "gap won", np.round(r["gap"], 3), "gap beat", np.round(r["gap_beat"], 3))
    print("all", {k: round(float(v), 3) for k, v in base.items()})
    s = len(p["ix"]) - 1
    g = groups(p, s)
    pick = np.flatnonzero(g >= 0)
    bench = sr.clean_prices(ix.to_frame("Close"))
    out, failed = [], 0
    for n, j in enumerate(pick, 1):
        r = research(yf, cols[j], bench)
        row = dict(s=cols[j][:-3], g=int(g[j]), px=p["close"][s, j], stop=m.STOP * p["atr"][s, j] / p["close"][s, j], score=p["score"][s, j])
        if isinstance(r, str):
            failed += 1
            row["failed"] = r
        else:
            f = {x["name"]: x for q in r["sections"].values() for x in q}
            row.update(n=r["company"], sec=r["sector"], f={k: [x["value"], x["unit"], x["as_of"]] if x["value"] is not None else x["why"] for k, x in f.items()},
                       flags=flags(f), warn=[c["detail"] for c in r["checks"] if c["result"] == "Warning"])
        out.append(row)
        if n % 50 == 0:
            print("researched", n, "of", len(pick), "failed", failed, flush=True)
        time.sleep(0.4)
    print("researched", len(pick), "failed", failed)
    if failed > 0.2 * len(pick):
        print("WARNING: many stocks could not be researched")
    data = tidy(dict(made=date.today().isoformat(), prices=p["ix"][s].date().isoformat(), listed=len(names), odds=table, base=base, stocks=out))
    text = seal(data, Path(__file__).with_name("cert.pem"))
    print("SEALED-BEGIN")
    for i in range(0, len(text), 2000):
        print(text[i:i + 2000])
    print("SEALED-END")


if __name__ == "__main__":
    main()
