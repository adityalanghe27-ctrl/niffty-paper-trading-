import sys, unittest
from pathlib import Path
import numpy as np
import pandas as pd
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import analysts as a, market as m, success as q
from test_market import fake


class T(unittest.TestCase):
    def setUp(self):
        self.o = fake(k=60); self.p = m.prepare(self.o); self.ix = pd.Series(np.linspace(1000, 1300, 900), self.p["ix"])

    def test_same_answer_as_the_past_test(self):
        n = 0
        for s in (400, 520, 640, 760):
            x = a.trades(self.p, self.ix, s); x = x[x.g == 0]; y = q.follow(self.p, self.ix, s); n += len(x)
            np.testing.assert_array_equal(x.j, y.j); np.testing.assert_allclose(x.ret, y.ret); np.testing.assert_array_equal(x.beat, y.beat)
            self.assertTrue((y.state == "finished").all())
        self.assertGreater(n, 10)

    def test_open_waiting_and_finished_never_flip(self):
        s = 640
        def cut(k): return q.follow(m.prepare({c: v.iloc[:k] for c, v in self.o.items()}), self.ix.iloc[:k], s).set_index("j")
        self.assertTrue((cut(s + 1).state == "waiting").all())
        mid, full = cut(s + 20), cut(900)
        done = mid[mid.state == "finished"]
        np.testing.assert_allclose(done.ret, full.loc[done.index].ret)
        z = q.summary(mid.reset_index(), "x"); self.assertEqual(z["trades"], z["open"] + z["finished"] + z["waiting"])


if __name__ == "__main__":
    unittest.main()
