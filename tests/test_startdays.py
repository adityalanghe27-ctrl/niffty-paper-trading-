import contextlib, io, sys, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import market as m, methods as z, startdays as t
from test_market import fake


class T(unittest.TestCase):
    def test_look_0_is_the_chosen_method_and_later_looks_move(self):
        o = fake(k=40, seed=5); ix = o["Close"].mean(axis=1); p = m.prepare(o); s, big = z.ranking(o, p, ix)
        want = z.plans(o, p, ix)["GOOD 3"][0]; got = t.shifted(s, big, p["ix"], 0)[0]
        self.assertTrue(len(got) > 5)
        for d in got: self.assertEqual(got[d], want[d])
        self.assertEqual([d - 7 for d in t.looks(p["ix"], 7)], t.looks(p["ix"], 0)[:len(t.looks(p["ix"], 7))])

    def test_no_future_prices(self):
        o = fake(k=40, seed=5); ix = o["Close"].mean(axis=1); o2 = {k: v.iloc[:700] for k, v in o.items()}
        f = t.shifted(*z.ranking(o, m.prepare(o), ix), o["Close"].index, 9); g = t.shifted(*z.ranking(o2, m.prepare(o2), ix.iloc[:700]), o2["Close"].index, 9)
        for a, b in zip(f, g):
            for d in b: self.assertEqual(a[d], b[d])

    def test_nifty_tax_by_hand(self):
        self.assertAlmostEqual(t.after_tax(pd.Series(np.linspace(1, 2, 253))), .875)


if __name__ == "__main__":
    unittest.main()
