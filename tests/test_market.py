import sys, unittest
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import market as m


def fake(n=900, k=12, seed=1):
    ix = pd.bdate_range("2015-01-01", periods=n)
    c = pd.DataFrame(100 * np.exp(np.random.default_rng(seed).normal(.0004, .015, (n, k)).cumsum(0)), ix, [f"S{i}" for i in range(k)])
    return {"Open": c.shift(1).fillna(100), "High": c * 1.01, "Low": c * .99, "Close": c, "Volume": c * 0 + 1e7}


class T(unittest.TestCase):
    def test_no_future_prices(self):
        o = fake(); full = m.prepare(o)
        for cut in (500, 700):
            part = m.prepare({k: v.iloc[:cut] for k, v in o.items()})
            for k in ("ok", "good", "score", "atr"):
                np.testing.assert_array_equal(part[k], full[k][:cut])

    def test_limits(self):
        p = m.prepare(fake()); v, t = m.run(p, "2016-06-01", "2018-05-31")
        self.assertGreater(len(t), 10)
        self.assertLessEqual((t.sell - t.buy).max(), m.HOLD)
        for d in range(t.buy.min(), t.sell.max()):
            self.assertLessEqual(((t.buy <= d) & (t.sell > d)).sum(), m.PLACES)
        self.assertGreater(v.min(), .5)

    def test_stop_costs_one_percent_and_money_adds_up(self):
        p = m.prepare(fake()); m.CASH, keep = 0.0, m.CASH
        try: v, t = m.run(p, "2016-06-01", "2018-05-31")
        finally: m.CASH = keep
        s = t[t.why == "stop"]
        self.assertGreater(len(s), 0)
        self.assertGreater(s.gain.min(), -.025)
        done = t[t.sell == t.sell.max()]
        last = int(t.sell.max() - p["ix"].searchsorted(pd.Timestamp("2016-06-01")))
        self.assertLess(abs(v.iloc[last] - 1 - t.gain.sum()), .15)

    def test_impossible_jump_earns_nothing(self):
        o = fake(); p = m.prepare(o); _, t = m.run(p, "2016-06-01", "2018-05-31"); b = t.iloc[0]
        for k in ("Open", "High", "Low", "Close"): o[k].iloc[b.buy + 1:, int(b.stock)] *= 10
        _, t2 = m.run(m.prepare(o), "2016-06-01", "2018-05-31")
        self.assertEqual(t2.iloc[0].why, "bad price"); self.assertLess(t2.iloc[0].ret, 0)


if __name__ == "__main__":
    unittest.main()
