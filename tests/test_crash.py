import sys, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import crash as c, market as m, methods as z
from test_market import fake


class T(unittest.TestCase):
    def test_flags(self):
        x = pd.DataFrame(100., range(60), range(3))
        x.iloc[30:, 0] = 80; x.iloc[30:, 1] = 90; x.iloc[31:, 1] = 74      # one-day fall of 20%; two smaller falls, 26% together
        d, f = c.crashing(x, "DAY", .15), c.crashing(x, "FELL", .25)
        self.assertEqual([list(np.flatnonzero(d[:, j])) for j in (0, 2)], [list(range(30, 40)), []])
        self.assertFalse(f[:, 0].any()); self.assertEqual(np.flatnonzero(f[:, 1])[0], 31)

    def test_same_as_leaders_without_a_rule_and_fills_the_place(self):
        o = fake(k=60, seed=3); ix = o["Close"].mean(axis=1); p = m.prepare(o); score, _ = z.ranking(o, p, ix)
        old = z.plans(o, p, ix)["GOOD 3"][0]; new = c.plan(score, list(old)); self.assertEqual(old, new)
        s = [d for d in old if len(old[d][1]) == 40][-1]; skip = np.zeros(score.shape, bool); skip[s, old[s][0][0]] = True
        b = c.plan(score, [s], skip)[s]; self.assertEqual(b[0][:19], old[s][0][1:]); self.assertEqual(len(b[0]), 20); self.assertEqual(b[1], old[s][1])


if __name__ == "__main__":
    unittest.main()
