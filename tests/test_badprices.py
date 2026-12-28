import sys, unittest
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import analysts as a, badprices as b, entry as q, market as m
from test_market import fake


class T(unittest.TestCase):
    def test_finds_missed_bonus_only(self):
        c = np.full((6, 6), 100.0); o = c.copy()
        o[3:, 0] = c[3:, 0] = 66.7          # missed 1-for-2 bonus
        o[3:, 1], c[3:, 1] = 98, 67         # real crash during the day
        o[3:, 2] = c[3:, 2] = 200           # false rise
        o[3:, 3] = c[3:, 3] = 77.5          # overnight fall between the fractions
        o[3, 4], c[3, 4] = 80, 95           # opened low, came back
        o[3:, 5] = c[3:, 5] = 50; c[2, 5] = np.nan   # missed split after a day without a price
        f, r, z, move = b.suspects(o, c)
        self.assertEqual([tuple(x) for x in np.argwhere(f)], [(3, 0), (3, 5)])
        self.assertEqual([tuple(x) for x in np.argwhere(r)], [(3, 2)])
        self.assertEqual([tuple(x) for x in np.argwhere(z)], [(3, 3)])
        self.assertAlmostEqual(move[3, 0], -0.333, places=3)

    def test_marks_the_right_trades(self):
        o = fake(k=40, seed=5); p = m.prepare(o); H = o["High"].to_numpy(float); s = 600
        j = np.flatnonzero(a.groups(p, s) >= 0); bad = np.zeros_like(p["close"], bool)
        bad[s + 2, j[3]] = bad[s + 1 + m.HOLD, j[7]] = True          # first and last day held
        bad[s + 1, j[4]] = bad[s + 2 + m.HOLD, j[5]] = True          # just outside
        t = b.trades(p, H, s, bad)
        self.assertEqual(set(t.index[t.hit]), {3, 7})
        self.assertEqual(len(t), len(q.measure(p, H, s)))


if __name__ == "__main__":
    unittest.main()
