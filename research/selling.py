"""Does the two-signs method survive harder, more realistic selling? Same trade as stress.py: exit 5 average daily ranges
below (3 is shown to compare), target 20%, 42 trading days, 0.3% cost a side. Changes, all fixed before any result was seen:

worse price  exits at the exit price or at the end of the time sell 1% lower (2% as a harsher look). Targets are limit orders: no change.
stuck        no sale on a day locked at its lower limit (falls 1.9% or more with no price range), nor at a close that is the day's low and
             sits on a 2, 5, 10 or 20% limit. The sale waits for the next open that is free. After 10 days stuck, half is lost.
refused      no purchase at a close locked at its upper limit in the same way. The trade is left out.

The method FAILS if, with all three at 1%, any of these happens:
  1. the average result is not above zero in both periods
  2. the average is not above what 5% a year on cash earns over the same days, in both periods
  3. the average is not above the Nifty 50 over the same days, in both periods
  4. the 90% range of the average since 2019 (six-month blocks) includes zero
Before tax. Companies that left the market are missing, which flatters every line. Prints totals only, never a company name.
"""
import numpy as np
import pandas as pd
import market as m
import signs as g
from stress import block

LIMITS, FLAT, WAIT = np.array([.02, .05, .10, .20]), .001, 10


def locks(C, H, L):
    """Tables: locked down all day, closed at the lower limit, closed at the upper limit."""
    pc = pd.DataFrame(C).ffill(limit=5).shift(1).to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        r = C / pc - 1
        flat = (H - L) <= FLAT * C
        on = lambda x: ((x[..., None] >= LIMITS - .003) & (x[..., None] <= LIMITS + .0005)).any(-1)
        down = flat & (r <= -.019)
        return down, down | (on(-r) & (C <= L * 1.0005)), (flat & (r >= .019)) | (on(r) & (C >= H * .9995))


def outcome(p, H, ix, s, j, stop_k, target, slip=0., lock=None):
    """exits.outcome with worse prices and stuck days. With slip 0 and no locks it gives the same numbers."""
    C, L, O = p["close"], p["low"], p["open"]
    down, low_close, high_close = lock if lock else (np.zeros(C.shape, bool),) * 3
    e = C[s + 1, j]
    stop, goal = e - stop_k * p["atr"][s, j], e * (1 + target)
    last, out, day = e.copy(), np.full(len(j), np.nan), np.full(len(j), s + 1 + m.HOLD)
    stuck = np.zeros(len(j), bool)

    def wait(n, d):
        """Sell share n at the first free open after day d."""
        stuck[n] = True
        for k in range(d + 1, min(d + 1 + WAIT, len(C))):
            if not np.isnan(C[k, j[n]]) and not down[k, j[n]]:
                o = O[k, j[n]]
                return (C[k, j[n]] if np.isnan(o) else o) * (1 - slip), k
        k = min(d + WAIT, len(C) - 1)
        return last[n] * (.5 if d + WAIT < len(C) else 1 - slip), k

    for d in range(s + 2, s + 2 + m.HOLD):
        c = C[d, j]
        have = np.isnan(out) & ~np.isnan(c)
        o = np.where(np.isnan(O[d, j]), c, O[d, j])
        bad = have & (c / last > 1.5)
        st = have & ~bad & (L[d, j] <= stop)
        tg = have & ~bad & ~st & (H[d, j] >= goal)
        out[bad], day[bad] = last[bad], d
        out[st], day[st] = (np.minimum(o, stop) * (1 - slip))[st], d
        out[tg], day[tg] = goal[tg], d
        last[have & ~bad & ~tg] = c[have & ~bad & ~tg]
        for n in np.flatnonzero(st & down[d, j]):
            out[n], day[n] = wait(n, d)
    left = np.isnan(out)
    end = s + 1 + m.HOLD
    dead = left & np.isnan(C[end + 1 - m.DEAD:end + 1][:, j]).all(0)
    out[left] = last[left] * (1 - slip)
    out[dead] = last[dead] * .5
    for n in np.flatnonzero(left & ~dead & low_close[end, j]):
        out[n], day[n] = wait(n, end)
    i = ix.to_numpy()
    r = out * (1 - m.FEE) / (e * (1 + m.FEE)) - 1
    return pd.DataFrame(dict(s=s, j=j, ret=r, over=r - (i[day] / i[s + 1] - 1 + .012 * (day - s - 1) / 252), days=day - s - 1,
                             cash=m.CASH * (day - s - 1) / 252, stuck=stuck, refused=high_close[s + 1, j]))


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < .95 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    H = o["High"].to_numpy(float)
    lock = locks(p["close"], np.fmax(H, p["close"]), p["low"])
    Q = g.signs(o, p, ix)
    both = Q["Within 5% of its 1-year high"] & Q["Top fifth for strong, steady rise"]
    me = [int(s) for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])]
    cut = p["ix"].searchsorted(pd.Timestamp("2019-01-01"))
    print("PRICES to", p["ix"][-1].date())
    ways = {"as tested before": (0., None), "1% worse": (.01, None), "stuck and refused": (0., lock), "ALL THREE": (.01, lock), "ALL, 2% worse": (.02, lock)}
    for k in (5, 3):
        for name, (slip, lk) in ways.items():
            t = []
            for s in me:
                j = np.flatnonzero(p["ok"][s] & ~np.isnan(p["score"][s]) & ~np.isnan(p["close"][s + 1]) & (p["atr"][s] > 0) & (5 * p["atr"][s] < p["close"][s + 1]))
                if len(j) >= 30:
                    t.append(outcome(p, H, ix, s, j, k, .20, slip, lk))
            t = pd.concat(t, ignore_index=True)
            f = both[t.s.to_numpy(), t.j.to_numpy()]
            fails = set()
            for when, w in (("since 2019", t.s >= cut - 1), ("2012-2018", t.s + 1 + m.HOLD < cut)):
                for who, q in (("TWO SIGNS", t[w & f]), ("ALL SHARES", t[w])):
                    no, q = int(q.refused.sum()), q[~q.refused]
                    lo, hi = block(q, "ret")
                    a, b = block(q, "over")
                    print(f"RESULT exit {k} | {name} | {when} | {who} n {len(q)} refused {no} stuck {int(q.stuck.sum())} won {100*(q.ret > 0).mean():.1f} avg {100*q.ret.mean():.2f} ({lo:.2f} to {hi:.2f}) "
                          f"cash {100*q.cash.mean():.2f} over Nifty {100*q.over.mean():.2f} ({a:.2f} to {b:.2f}) days {q.days.mean():.0f} worst5 {100*q.ret.quantile(.05):.1f}")
                    if who == "TWO SIGNS":
                        fails |= {1} if q.ret.mean() <= 0 else set()
                        fails |= {2} if q.ret.mean() <= q.cash.mean() else set()
                        fails |= {3} if q.over.mean() <= 0 else set()
                        fails |= {4} if when == "since 2019" and lo <= 0 else set()
            if name == "ALL THREE":
                print(f"VERDICT exit {k}:", f"FAILS rules {sorted(fails)}" if fails else "PASSES all four rules")


if __name__ == "__main__":
    main()
