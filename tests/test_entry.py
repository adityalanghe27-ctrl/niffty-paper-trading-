import sys, unittest
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import analysts as a, market as m, entry as q
from test_market import fake


class T(unittest.TestCase):
    def test_every_trade_by_hand(self):
        o = fake(k=40, seed=5); p = m.prepare(o); H = o["High"].to_numpy(float); s = 600
        t = q.measure(p, H, s); g = a.groups(p, s); js = np.flatnonzero(g >= 0); C, L, O = p["close"], p["low"], p["open"]; seen = set()
        for (x, y), z in t.groupby(["x", "y"]):
            for j, (_, r) in zip(js, z.iterrows()):
                e = C[s + 1, j]; res, px = 0, C[s + 1 + m.HOLD, j]
                for d in range(s + 2, s + 2 + m.HOLD):
                    if L[d, j] <= e * (1 - x / 100): res, px = -1, min(O[d, j], e * (1 - x / 100)); break
                    if H[d, j] >= e * (1 + y / 100): res, px = 1, e * (1 + y / 100); break
                self.assertEqual(r.res, res); self.assertAlmostEqual(r.ret, px * (1 - m.FEE) / (e * (1 + m.FEE)) - 1, places=9); seen.add(res)
        self.assertEqual(seen, {-1, 0, 1})


if __name__ == "__main__":
    unittest.main()
