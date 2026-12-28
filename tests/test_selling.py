import sys, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import exits, market as m, selling as z
from test_market import fake

K = (1 - m.FEE) / (1 + m.FEE)


def flat(k):
    C = np.full((m.HOLD + 20, k), 100.)
    return C, C.copy(), C.copy(), C.copy()


def go(C, H, L, O, **kw):
    p = dict(close=C, low=L, open=O, atr=np.full(C.shape, 2.))
    return z.outcome(p, H, pd.Series(np.full(len(C), 1.)), 1, np.arange(C.shape[1]), 3, .10, **kw)


class T(unittest.TestCase):
    def test_same_as_before_without_changes(self):
        o = fake(k=40, seed=5); p = m.prepare(o); H = o["High"].to_numpy(float); ix = o["Close"].iloc[:, 0]; j = np.flatnonzero(p["ok"][600])
        for k in (3, 5):
            a, b = exits.outcome(p, H, ix, 600, j, k, .1), z.outcome(p, H, ix, 600, j, k, .1)
            np.testing.assert_allclose(a.ret, b.ret); np.testing.assert_allclose(a.ret - a.nifty, b.over)

    def test_worse_price_only_on_exit_and_time(self):
        C, H, L, O = flat(3); H[5, 0] = 111; L[5, 1] = 90
        np.testing.assert_allclose(go(C, H, L, O, slip=.01).ret, [1.1 * K - 1, .94 * .99 * K - 1, .99 * K - 1])

    def test_locked_days_wait_for_the_next_open(self):
        C, H, L, O = flat(3)
        for d, x in ((5, 90.), (6, 81.)):                 # two days locked at the 10% limit, then free at 75
            for q in (C, H, L, O): q[d, 0] = x
        C[7:, 0] = 76; H[7:, 0] = 78; L[7:, 0] = 74; O[7:, 0] = 75
        end = 2 + m.HOLD                                  # share 1 closes at its lower limit on the last day
        C[end:, 1] = L[end:, 1] = 95; O[end + 1:, 1] = H[end + 1:, 1] = 96
        C[2, 2] = H[2, 2] = 110; C[3:, 2] = H[3:, 2] = L[3:, 2] = O[3:, 2] = 110     # bought at the upper limit
        r = go(C, H, L, O, lock=z.locks(C, H, L))
        np.testing.assert_allclose(r.ret, [.75 * K - 1, .96 * K - 1, K - 1])
        self.assertEqual(list(r.stuck), [True, True, False]); self.assertEqual(list(r.refused), [False, False, True])
        self.assertEqual(r.days[0], 5)


if __name__ == "__main__":
    unittest.main()
