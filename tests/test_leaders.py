import json, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "research"), str(Path(__file__).resolve().parent)]
import leaders as l, market as m, methods as z
from test_market import fake


class T(unittest.TestCase):
    def test_same_order_as_the_tested_method(self):
        o = fake(k=60, seed=3); ix = o["Close"].mean(axis=1); plan = z.plans(o, m.prepare(o), ix)["LEADERS"][0]
        s = [d for d in plan if plan[d][0]][-1]
        cut = {k: v.iloc[:s + 1] for k, v in o.items()}
        t, _ = l.top(cut, m.prepare(cut), ix.iloc[:s + 1], 20)
        self.assertEqual([x[0] for x in t], [f"S{j}" for j in plan[s][0]])

    def test_lock_opens_only_with_the_key(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k -out {d}/c -days 2 -subj /CN=t", shell=True, check=True, capture_output=True)
            x = l.seal({"top": ["SECRET"]}, open(f"{d}/c").read())
            self.assertNotIn("SECRET", x)
            r = subprocess.run(["openssl", "cms", "-decrypt", "-inform", "PEM", "-inkey", f"{d}/k"], input=x.encode(), capture_output=True, check=True)
            self.assertEqual(json.loads(r.stdout), {"top": ["SECRET"]})
        with self.assertRaises(SystemExit): l.seal({}, "")


if __name__ == "__main__":
    unittest.main()
