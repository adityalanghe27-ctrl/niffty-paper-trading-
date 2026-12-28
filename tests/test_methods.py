import sys, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import market as m, methods as z
from test_market import fake


def flat(n=60, k=3):
    ix = pd.bdate_range("2020-01-01", periods=n)
    return ix, {x: pd.DataFrame(100., ix, range(k)) for x in ("Open", "High", "Low", "Close", "Volume")}


class T(unittest.TestCase):
    def setUp(self): self.keep, m.CASH = m.CASH, 0.
    def tearDown(self): m.CASH = self.keep

    def test_costs_and_tax_by_hand(self):
        ix, o = flat()
        for x in ("Open", "High", "Low", "Close"): o[x].iloc[20:] = 120
        q = z.clean(o) | {"atr": np.full((60, 3), 2.)}
        plan, F = {5: ([0], {0}), 30: ([], set())}, m.FEE
        want = 1.2 * (1 - .01) * (1 - F) / (1.005 * (1 + F))
        v, _, n = z.account(q, ix, plan, 0, 59, 1, (.005, .01), tax=0)
        self.assertAlmostEqual(v.iloc[-1], want); self.assertEqual(n, 1)
        self.assertAlmostEqual(z.account(q, ix, plan, 0, 59, 1, (.005, .01))[0].iloc[-1], want - .2 * (want - 1))

    def test_stop_target_time(self):
        for change, kw, px in ((("Low", 10, 80.), dict(stop=5), 90 * .99), (("High", 10, 125.), dict(target=.2), 120), ((None, 0, 0), dict(hold=8), 100 * .99)):
            ix, o = flat()
            if change[0]: o[change[0]].iloc[change[1], 0] = change[2]
            q = z.clean(o) | {"atr": np.full((60, 3), 2.)}
            v = z.account(q, ix, {5: ([0], None)}, 0, 59, 1, (0, .01), tax=0, **kw)[0]
            self.assertAlmostEqual(v.iloc[-1], px / 100 * (1 - m.FEE) / (1 + m.FEE))

    def test_false_jump_earns_nothing_and_dead_share_halves(self):
        ix, o = flat()
        for x in ("Open", "High", "Low", "Close"): o[x].iloc[20:, 0] = 500; o[x].iloc[20:, 1] = np.nan
        q = z.clean(o) | {"atr": np.full((60, 3), 2.)}
        self.assertAlmostEqual(z.account(q, ix, {5: ([0], {0})}, 0, 59, 1, (0, 0), tax=0)[0].iloc[-1], 1 / (1 + m.FEE))
        self.assertAlmostEqual(z.account(q, ix, {5: ([1], {1})}, 0, 59, 1, (0, 0), tax=0)[0].iloc[-1], .5 / (1 + m.FEE))

    def test_good_rules_by_hand(self):
        ix, o = flat(k=4)
        for x in ("Open", "High", "Low", "Close"): o[x].iloc[8:, 1] = 90
        q = z.clean(o) | {"atr": np.full((60, 4), 2.)}
        looks = [5, 15, 25, 35, 45]                       # share 0 stays top 20, 1 stays good at a loss, 2 leaves the top 40 at the first look
        plan = {s: ([0, 1, 2] if s == 5 else [0], {0, 1, 2} if s == 5 else {0, 1}) for s in looks}
        run = lambda good: z.account(q, ix, plan, 0, 59, 4, (0, 0), tax=0, good=good)[2]
        self.assertEqual(run("3"), 2)                     # 2 at look 1, 1 at look 3, 0 goes on
        self.assertEqual(run("GAIN"), 6)                  # flat price is no gain: 0 is sold at all 4 looks (and bought again), 1 and 2 at the first
        self.assertEqual(run("STOP"), 3)                  # 0 is sold at look 3 and bought back a month later

    def test_plans_use_no_future_prices(self):
        o = fake(k=40, seed=5); ix = o["Close"].mean(axis=1); full = z.plans(o, m.prepare(o), ix)
        o2 = {k: v.iloc[:700] for k, v in o.items()}; part = z.plans(o2, m.prepare(o2), ix.iloc[:700])
        for name in full:
            for s, v in part[name][0].items():
                if s in full[name][0]: self.assertEqual(v, full[name][0][s])
        a = [set(v[0]) for v in full["NO REPEAT"][0].values()]
        self.assertTrue(all(not x & y for x, y in zip(a, a[1:])))
        self.assertTrue(any(len(v[0]) for v in full["LEADERS"][0].values()))


if __name__ == "__main__":
    unittest.main()
