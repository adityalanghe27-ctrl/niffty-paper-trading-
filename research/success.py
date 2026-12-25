"""Success rate agent: how often the "strong rising stocks" trade really worked. Prints and saves totals only.

past   every finished month-end trade, by the year it started
live   groups of trades recorded at every month-end from 31 December 2026. A trade counts as a success if it made
       money after costs. It is finished when it hits its exit price or reaches 42 trading days. The first count of
       each group is kept. Trades that later vanish from the price data are shown as unresolved, never as wins.
       Groups overlap and move together, so the number of groups matters more than the number of trades.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import analysts as a
import market as m

FIRST = "2026-12-31"
FILE = Path(__file__).resolve().parents[1] / "site" / "success.json"


def follow(p, ix, s):
    """The same trade as analysts.trades, but it also works while trades are still open."""
    g = a.groups(p, s)
    C, L, O = p["close"], p["low"], p["open"]
    j = np.flatnonzero(g == 0)
    if s + 1 >= len(C):
        return pd.DataFrame(dict(j=j, state="waiting", ret=np.nan, beat=False))
    j = j[~np.isnan(C[s + 1, j]) & (p["atr"][s, j] > 0) & (m.STOP * p["atr"][s, j] < C[s + 1, j])]
    i, rows, end = ix.to_numpy(), [], min(s + 1 + m.HOLD, len(C) - 1)
    for k in j:
        e = C[s + 1, k]
        stop, last, px, day = e - m.STOP * p["atr"][s, k], e, None, end
        for d in range(s + 2, end + 1):
            c = C[d, k]
            if np.isnan(c):
                continue
            if c / last > 1.5:
                px, day = last, d
                break
            if L[d, k] <= stop:
                px, day = min(O[d, k] if not np.isnan(O[d, k]) else c, stop), d
                break
            last = c
        done = px is not None or end == s + 1 + m.HOLD
        if px is None and end - s > m.DEAD and np.isnan(C[end - m.DEAD + 1:end + 1, k]).all():
            px = last * 0.5                   # stopped trading: assume half is lost
        r = (last if px is None else px) * (1 - m.FEE) / (e * (1 + m.FEE)) - 1
        nifty = i[day] / i[s + 1] - 1 + 0.012 * (day - s - 1) / 252
        rows.append((k, "finished" if done else "open", r, r > nifty))
    return pd.DataFrame(rows, columns=["j", "state", "ret", "beat"])


def summary(t, start):
    f, o = t[t.state == "finished"], t[t.state == "open"]
    return dict(start=start, trades=len(t), waiting=int((t.state == "waiting").sum()), open=len(o), open_up=int((o.ret > 0).sum()),
                finished=len(f), won=int((f.ret > 0).sum()), beat=int(f.beat.sum()), avg=round(float(f.ret.mean()), 4) if len(f) else None)


def cohorts(p):
    return [int(s) for s in m.month_ends(p["ix"]) if p["ix"][s] >= pd.Timestamp(FIRST)]


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < 0.8 * len(names):
        raise SystemExit("Stopped, record unchanged: too many prices are missing")
    p = m.prepare(o)
    old = json.loads(FILE.read_text()) if FILE.exists() else {"live": []}
    if p["ix"][-1] < pd.Timestamp(old.get("prices", "2026-12-24")):
        raise SystemExit("Stopped, record unchanged: prices are older than last time")
    t = pd.concat([a.trades(p, ix, s) for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])])
    t = t[t.g == 0]
    y = pd.Series(p["ix"][t.s + 1].year, t.index)
    past = [dict(year=int(k), trades=len(q), won=round(q.won.mean(), 4), beat=round(q.beat.mean(), 4), avg=round(q.ret.mean(), 4)) for k, q in t.groupby(y.to_numpy())]
    live = [summary(follow(p, ix, s), str(p["ix"][s].date())) for s in cohorts(p)]
    first = {x["start"]: x["first"] for x in old["live"] if "first" in x}
    for x in live:
        x["first"] = first.get(x["start"], x["trades"])
        x["unresolved"] = max(0, x["first"] - x["trades"])
        if abs(x["trades"] - x["first"]) > 0.05 * x["first"] + 1:
            raise SystemExit(f"Stopped, record unchanged: the group from {x['start']} went from {x['first']} to {x['trades']} trades")
    out = dict(prices=str(p["ix"][-1].date()), past=[x for x in past if x["trades"] >= 100], live=live)
    FILE.write_text(json.dumps(out, indent=1, allow_nan=False))
    print("RESULT " + json.dumps(out))


if __name__ == "__main__":
    main()
