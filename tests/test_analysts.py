import base64, gzip, json, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import analysts as a, market as m
from test_market import fake
import pandas as pd


class T(unittest.TestCase):
    def setUp(self):
        self.o = fake(k=40); self.p = m.prepare(self.o); self.ix = pd.Series(1000.0, self.p["ix"])

    def test_trade_by_hand(self):
        s = 500; t = a.trades(self.p, self.ix, s); self.assertGreater(len(t), 30)
        for _, x in t.iterrows():
            j = int(x.j); C, L, O = (self.p[k][:, j] for k in ("close", "low", "open"))
            e, stop = C[s + 1], C[s + 1] - 3 * self.p["atr"][s, j]; px = C[s + 1 + m.HOLD]
            for d in range(s + 2, s + 2 + m.HOLD):
                if L[d] <= stop: px = min(O[d], stop); break
            self.assertAlmostEqual(x.ret, px * (1 - m.FEE) / (e * (1 + m.FEE)) - 1, places=9)

    def test_groups_use_no_future(self):
        part = m.prepare({k: v.iloc[:501] for k, v in self.o.items()})
        np.testing.assert_array_equal(a.groups(part, 500), a.groups(self.p, 500))

    def test_missing_gives_no_flag(self):
        self.assertEqual(a.flags({"Net profit growth": {"value": None}}), ([], []))
        self.assertEqual(a.flags({"Net profit growth": {"value": -3.0}, "Debt to equity": {"value": .2}}), (["Low debt"], ["Profit fell"]))

    def test_sealed_output_opens_only_with_key(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k -out {d}/c -days 2 -subj /CN=x", shell=True, check=True, capture_output=True)
            t = base64.b64decode(a.seal({"x": "SECRETNAME"}, f"{d}/c")); self.assertNotIn(b"SECRETNAME", t)
            r = subprocess.run(["openssl", "smime", "-decrypt", "-binary", "-inform", "DER", "-inkey", f"{d}/k", "-recip", f"{d}/c"], input=t, capture_output=True, check=True)
            self.assertEqual(json.loads(gzip.decompress(r.stdout)), {"x": "SECRETNAME"})


if __name__ == "__main__":
    unittest.main()
