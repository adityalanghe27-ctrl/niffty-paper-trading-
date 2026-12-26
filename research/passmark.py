"""How much does passing the practice test mean?

Fixed before any result was seen. The practice test: 30 finished trades (3 monthly batches of 10), and all of: made money after
costs, beat the Nifty 50 over the same days, picks beat the other stocks on the list (50), never fell more than 15%.
Here the list is 50 random stocks from the top fifth for a strong, steady rise, and the 10 picks are RANDOM, so any pass is luck.
Three methods as on the page: A = 10 random, normal exit; B = another 10 random, normal exit; C = B's stocks with the wide exit.
The test is called weak if a random method passes more than 10% of the time, or any one of the three more than 20%.
It is called useful only if, after a pass, the next 30 trades (starting when the first are finished) did better than after a fail.
Prints totals only, never a company name.
"""
import numpy as np
import pandas as pd
import exits as x
import market as m
import signs as g

DRAWS = 300


def main():
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < .95 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    p = m.prepare(o)
    H, C = o["High"].to_numpy(float), p["close"]
    top = g.signs(o, p, ix)["Top fifth for strong, steady rise"]
    me = [s for s in m.month_ends(p["ix"]) if s + 1 + m.HOLD < len(p["ix"])]
    M = []
    for s in me:
        j = np.flatnonzero(p["ok"][s] & top[s] & ~np.isnan(p["score"][s]) & ~np.isnan(C[s + 1]) & (p["atr"][s] > 0) & (5 * p["atr"][s] < C[s + 1]))
        if len(j) < 50:
            M.append(None)
            continue
        d = {}
        for k in (3, 5):
            t = x.outcome(p, H, ix, s, j, k, .20)
            path = pd.DataFrame(C[s + 1:s + 2 + m.HOLD, j]).ffill().to_numpy() / C[s + 1, j] - 1
            for i, e in enumerate(t.end.to_numpy() - s - 1):
                path[e:, i] = t.ret.iloc[i]
            d[k] = (t.ret.to_numpy(), (t.ret - t.nifty).to_numpy(), path)
        M.append((s, len(j), d))
    rng = np.random.default_rng(1)

    def result(ms, pick, k):
        """pick: for each month (list of 50, positions of the 10 in it)"""
        r = np.concatenate([M[a][2][k][0][L[q]] for a, (L, q) in zip(ms, pick)])
        v = np.concatenate([M[a][2][k][1][L[q]] for a, (L, q) in zip(ms, pick)])
        al = np.concatenate([M[a][2][k][0][L] for a, (L, q) in zip(ms, pick)])
        s0 = M[ms[0]][0]
        eq = np.zeros(M[ms[-1]][0] - s0 + m.HOLD + 1)
        for a, (L, q) in zip(ms, pick):
            z = M[a][2][k][2][:, L[q]].sum(1)
            b = M[a][0] - s0
            eq[b:b + len(z)] += z
            eq[b + len(z):] += z[-1]
        eq = 30 + eq
        fall = (eq / np.maximum(np.maximum.accumulate(eq), 30) - 1).min()
        G = [r.mean() > 0, v.mean() > 0, r.mean() > al.mean(), fall > -.15]
        return G, r.mean(), v.mean()

    def deal(ms):
        A, B = [], []
        for a in ms:
            L = rng.choice(M[a][1], 50, replace=False)
            A.append((L, rng.choice(50, 10, replace=False)))
            B.append((L, rng.choice(50, 10, replace=False)))
        return A, B

    cut = p["ix"].searchsorted(pd.Timestamp("2019-01-01"))
    R = []
    for i in range(len(me) - 7):
        now, nxt = [i, i + 1, i + 2], [i + 5, i + 6, i + 7]
        if any(M[a] is None for a in now + nxt):
            continue
        for _ in range(DRAWS):
            (A, B), (A2, B2) = deal(now), deal(nxt)
            q = [result(now, A, 3), result(now, B, 3), result(now, B, 5)]
            n = [result(nxt, A2, 3), result(nxt, B2, 3), result(nxt, B2, 5)]
            R.append([M[i][0] >= cut - 1] + [all(z[0]) for z in q] + [c for z in q for c in z[0]] + [w for z in n for w in z[1:]])
    R = np.array(R, float)
    for nm, w in (("new", R[:, 0] == 1), ("old", R[:, 0] == 0), ("all", R[:, 0] >= 0)):
        Z = R[w]
        P = Z[:, 1:4] > 0
        print(f"PASS {nm} starts {len(Z)//DRAWS} normalA {100*P[:,0].mean():.1f} normalB {100*P[:,1].mean():.1f} wide {100*P[:,2].mean():.1f} any {100*P.any(1).mean():.1f} | each test A {np.round(100*Z[:,4:8].mean(0),1)} wide {np.round(100*Z[:,12:16].mean(0),1)}")
        for c, lab in ((0, "normal"), (2, "wide")):
            for v, t in ((True, "after pass"), (False, "after fail")):
                q = Z[P[:, c] == v]
                a, b = q[:, 16 + 2 * c], q[:, 17 + 2 * c]
                print(f"NEXT {nm} {lab} {t} n {len(q)} made money {100*(a > 0).mean():.1f} avg {100*a.mean():.2f} beat Nifty {100*(b > 0).mean():.1f} over {100*b.mean():.2f}")


if __name__ == "__main__":
    main()
