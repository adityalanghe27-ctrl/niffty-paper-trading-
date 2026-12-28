"""How many price falls look like a missed bonus or split, and do they change the entry check? Counts only, never stock names.

A missed bonus or split shows as an overnight fall to a simple fraction of the old price. All limits were fixed before any result:
suspect     open is within 2% of old close times a simple fraction, and the day closes 15% or more below the old close
             (a rise is the same thing the other way up)
comparison  the same test at points halfway between the fractions. Real crashes land there just as easily, so
             only the extra falls near the true fractions point to missed bonuses and splits
listed      Yahoo's own list shows a split within 5 days of the suspect day: the strongest sign
Leaving out suspects also leaves out some real crashes, so the second entry table is a best case, not a corrected one.
"""
import json
import numpy as np
import pandas as pd
import analysts as a
import entry as q
import market as m

RATIOS = np.array([4 / 5, 3 / 4, 2 / 3, 3 / 5, 1 / 2, 2 / 5, 1 / 3, 1 / 4, 1 / 5, 1 / 10])
BETWEEN = np.sqrt(RATIOS[:-1] * RATIOS[1:])
NEAR, MOVE = 0.02, 0.15


def near(x, points):
    return (np.abs(x[..., None] / points - 1) <= NEAR).any(-1)


def suspects(open_, close):
    """Day by stock tables: suspect falls, suspect rises, falls at the comparison points, close to close move."""
    pc = pd.DataFrame(close).ffill(limit=5).shift(1).to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        g, r = open_ / pc, close / pc
        fall, rise = r <= 1 - MOVE, r >= 1 / (1 - MOVE)
        return near(g, RATIOS) & fall, near(1 / g, RATIOS) & rise, near(g, BETWEEN) & fall, r - 1


def listed(names, marks, ix):
    """Which suspect days have a split in Yahoo's list within 5 days. Also how many names could not be checked."""
    import yfinance as yf
    out, failed, have = np.zeros_like(marks), 0, 0
    for j in np.flatnonzero(marks.any(0)):
        try:
            s = yf.Ticker(names[j]).splits
        except Exception:
            failed += 1
            continue
        if len(s):
            have += 1
            t = pd.to_datetime(s.index).tz_localize(None).normalize()
            for d in np.flatnonzero(marks[:, j]):
                out[d, j] = (np.abs((t - ix[d]).days) <= 5).any()
    return out, failed, have


def trades(p, high, s, bad):
    """The entry check's own trades for day s, marked if a suspect day falls while the share is held."""
    t = q.measure(p, high, s)
    g = a.groups(p, s)
    j = np.flatnonzero((g >= 0) & ~np.isnan(p["close"][s + 1]) & (p["atr"][s] > 0))     # same order as entry.measure
    return t.assign(hit=bad[s + 2:s + 2 + m.HOLD][:, j].any(0)[t.index.to_numpy()])


def summary(t):
    z = t.assign(target=t.res == 1, stop=t.res == -1, won=t.ret > 0).groupby(["x", "y"])
    return z[["target", "stop", "won", "ret"]].mean()


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < 0.8 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    cols, days = list(o["Close"].columns), p["ix"]
    for k in ("Open", "High"):
        if list(o[k].columns) != cols:
            raise SystemExit("Stopped: columns do not match")
    fall, rise, other, r = suspects(p["open"], p["close"])
    new = np.asarray(days >= pd.Timestamp("2019-01-01"))[:, None]
    near_pool = pd.DataFrame(p["ok"]).astype(float).rolling(42, min_periods=1).max().shift(1).fillna(0).to_numpy() > 0
    count = lambda x: dict(days=int(x.sum()), stocks=int(x.any(0).sum()))
    out = dict(prices=str(days[-1].date()), stocks=len(cols), pool=int((p["ok"] & new).any(0).sum()), points=[len(RATIOS), len(BETWEEN)])
    for name, use in (("all", new), ("tradable", new & near_pool)):
        out[name] = dict(fall=count(fall & use), fall_under_35=count(fall & use & (r >= -0.35)), rise=count(rise & use), comparison=count(other & use),
                         any_fall_15=count((r <= -MOVE) & use),
                         by_point={f"{x:.2f}": int((near(np.nan_to_num(p["open"] / pd.DataFrame(p["close"]).ffill(limit=5).shift(1).to_numpy()), np.array([x])) & fall & use).sum()) for x in RATIOS})
    print("COUNTS " + json.dumps(out), flush=True)
    marks = (fall | rise) & new & near_pool
    yes, failed, have = listed(cols, marks, days)
    print("LISTED " + json.dumps(dict(falls=int((yes & fall).sum()), rises=int((yes & rise).sum()), of=int(marks.sum()), names_failed=failed, names=int(marks.any(0).sum()), names_with_a_split_list=have)), flush=True)
    cut = days.searchsorted(pd.Timestamp("2019-01-01"))
    high = o["High"].to_numpy(float)
    t = pd.concat(trades(p, high, int(s), fall | rise) for s in m.month_ends(days) if s >= cut - 1 and s + 1 + m.HOLD < len(days))
    one = t[(t.x == t.x.iloc[0]) & (t.y == t.y.iloc[0])]
    was, now = summary(t), summary(t[~t.hit])
    d = now - was
    print("TRADES " + json.dumps(dict(trades=len(one), touched=int(one.hit.sum()))))
    print("CHANGE " + json.dumps({k: dict(least=round(float(d[k].min()), 5), most=round(float(d[k].max()), 5)) for k in d}))
    print("EXAMPLE exit 10, target 20: " + json.dumps(dict(before=was.loc[(10, 20)].round(4).to_dict(), after=now.loc[(10, 20)].round(4).to_dict())))


if __name__ == "__main__":
    main()
