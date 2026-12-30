"""Was the Leaders result luck of the calendar? GOOD 3 from methods.py, unchanged, run 20 times: the monthly look falls 0 to 19
trading days after each month end (0 is the chosen method). Everything below was fixed before any result was seen.

Costs: hard (0.3% a side, 0.5% worse buying, 1% worse selling). Tax: 20% of each year's net realised gain, losses carried forward.
Yardsticks after tax: Nifty 50 with 1.2% dividends, 12.5% tax on the gain at the end; EQUAL (200 most traded shares) at the same 20 looks.
Idle cash earns 5%; the main result is repeated with 3% and 0%.

HOLDS UP only if, after costs and tax, in 2012-2018 and since 2019:
  1. the middle (median) of the 20 results beats the Nifty 50
  2. the middle beats the middle of EQUAL
  3. at least 15 of the 20 beat the Nifty 50
Known weakness: delisted companies are missing, which flatters every stock result. Prints totals only, never a company name.
"""
import numpy as np
import pandas as pd
import market as m
import methods as z

SPANS = {"2012-2018": ("2012-01-02", "2018-12-31"), "since 2019": ("2019-01-01", "2099-01-01"), "since 2012": ("2012-01-02", "2099-01-01")}
OFFSETS, GAIN_TAX = range(20), .125


def looks(ix, k):
    return [int(s) + k for s in m.month_ends(ix) if s >= 260 and s + k < len(ix) - 1]


def shifted(score, big, ix, k):
    """The GOOD 3 plan and the EQUAL plan with every look moved k trading days later."""
    order = lambda s: [int(j) for j in np.argsort(-np.where(np.isnan(score[s]), -np.inf, score[s])) if not np.isnan(score[s, j])]
    me = looks(ix, k)
    six = [s for s in me if ix[s - k].month in (6, 12)]
    lead = {s: (order(s)[:20], set(order(s)[:40])) for s in me}
    every = {s: ([int(j) for j in np.flatnonzero(big[s])], set(np.flatnonzero(big[s]).tolist())) for s in six}
    return lead, every


def after_tax(b):
    end = b.iloc[-1] / b.iloc[0]
    return (end - max(end - 1, 0) * GAIN_TAX) ** (252 / (len(b) - 1)) - 1


def line(name, x):
    x = 100 * np.array(x)
    return f"{name} middle {np.median(x):.1f} average {x.mean():.1f} worst {x.min():.1f} best {x.max():.1f}"


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < .95 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    q, days = z.clean(o) | {"atr": p["atr"]}, p["ix"]
    print("PRICES to", days[-1].date())
    nifty = ix * (1 + z.DIV) ** (np.arange(len(ix)) / 252)
    score, big = z.ranking(o, p, ix)
    P = {k: shifted(score, big, days, k) for k in OFFSETS}
    same = z.plans(o, p, ix)["GOOD 3"][0]
    if any(P[0][0][s] != v for s, v in same.items() if s in P[0][0]):
        raise SystemExit("Stopped: look 0 is not the chosen method")
    ok, slip, keep = [], z.COSTS["hard"], m.CASH
    for w, (a, e) in SPANS.items():
        i, k = days.searchsorted(pd.Timestamp(a)), days.searchsorted(pd.Timestamp(e), side="right") - 1
        b = nifty.iloc[i:k + 1]
        n = after_tax(b)
        print(f"RESULT {w} | NIFTY 50 | before tax {100*z.yearly(b):.1f} after tax {100*n:.1f} deepest fall {100*z.fall(b):.0f}")
        go = lambda plan, slots, **kw: z.account(q, days, plan, i, k, slots, slip, **kw)[0]
        for cash in (.05, .03, 0.):
            m.CASH = cash
            v = [go(P[s][0], 20, good="3") for s in OFFSETS]
            y = [z.yearly(x) for x in v]
            print(f"RESULT {w} | GOOD 3, cash {100*cash:.0f}% | {line('after tax', y)} | beat Nifty {sum(x > n for x in y)} of 20 | deepest fall middle {100*np.median([z.fall(x) for x in v]):.0f} worst {100*min(z.fall(x) for x in v):.0f}")
            if cash == .05:
                main_y = y
                print(f"EACH {w} | " + " ".join(f"{100*x:.1f}" for x in y))
                print(f"RESULT {w} | GOOD 3 | {line('before tax', [z.yearly(go(P[s][0], 20, good='3', tax=0)) for s in OFFSETS])}")
        m.CASH = keep
        eq = [z.yearly(go(P[s][1], 200)) for s in OFFSETS]
        print(f"RESULT {w} | EQUAL | {line('after tax', eq)}")
        if w != "since 2012":
            t = [np.median(main_y) > n, np.median(main_y) > np.median(eq), sum(x > n for x in main_y) >= 15]
            print(f"CHECK {w}: middle beats Nifty {t[0]}, middle beats EQUAL {t[1]}, 15 of 20 beat Nifty {t[2]}")
            ok += t
    print("HOLDS UP" if all(ok) else "DOES NOT HOLD UP")


if __name__ == "__main__":
    main()
