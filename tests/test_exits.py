import sys, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import exits, market as m


class T(unittest.TestCase):
    def test_paths(self):
        n = m.HOLD + 5
        C = np.full((n, 4), 100.); H, L, O = C.copy(), C.copy(), C.copy()
        H[5, 0] = 111                      # target only
        L[5, 1] = 90                       # exit only
        H[5, 2], L[5, 2] = 111, 90         # both on one day: exit counts
        p = dict(close=C, low=L, open=O, atr=np.full((n, 4), 2.))
        r = exits.outcome(p, H, pd.Series(np.full(n, 1.)), 1, np.arange(4), 3, .10).ret
        k = (1 - m.FEE) / (1 + m.FEE)
        np.testing.assert_allclose(r, [1.1 * k - 1, .94 * k - 1, .94 * k - 1, k - 1])


if __name__ == "__main__":
    unittest.main()
