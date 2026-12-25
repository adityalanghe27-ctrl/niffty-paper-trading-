import copy, json, math, random, sys, unittest
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine as e


def prices(n=900, seed=3):
    r, d, p, out = random.Random(seed), date(2021, 1, 1), 100.0, []
    while len(out) < n:
        if d.weekday() < 5:
            p *= math.exp(r.gauss(0, .012)); out.append((d.isoformat(), p))
        d += timedelta(1)
    return out


def play(c, start, end=None, approve=False):
    s = e.update(None, c[:start], date.fromisoformat(c[start - 1][0]))
    for i in range(start + 1, (end or len(c)) + 1):
        wait = approve and any(p["status"] == "waiting" for p in s["proposals"])
        if wait:
            e.decide(s, "approve", date.fromisoformat(s["last_date"]))
        s = e.update(s, c[:i], date.fromisoformat(c[i - 1][0]))
    return s


class T(unittest.TestCase):
    def test_same_result_daily_or_in_one_catch_up(self):
        c = prices(); a = play(c, 300)
        b = e.update(e.update(None, c[:300], date.fromisoformat(c[299][0])), c, date.fromisoformat(c[-1][0]))
        self.assertEqual(json.dumps(a), json.dumps(b))
        n = len(a["history"])
        self.assertEqual(len(e.update(a, c, date.fromisoformat(c[-1][0]))["history"]), n)

    def test_nothing_fills_on_the_start_day(self):
        s = play(prices(), 300, 300)
        self.assertEqual(set(s["history"][0].values()) - {s["start"]}, {e.START})
        self.assertFalse(s["trades"])

    def test_my_account_needs_approval(self):
        c = prices(); s = play(c, 300)
        self.assertEqual(e.units(s["accounts"]["mine"]), 0)
        s = play(c, 300, approve=True)
        self.assertTrue(any(t["account"] == "mine" for t in s["trades"]))
        for p in s["proposals"]:
            if p["status"] == "filled": self.assertGreater(p["filled"], p["decided"])

    def test_instant_approval_matches_the_rule_at_the_start(self):
        s = play(prices(), 300, 310, approve=True)
        self.assertAlmostEqual(s["history"][-1]["mine"], s["history"][-1]["half"], places=1)

    def test_reject_and_no_double_decision(self):
        c = prices(); s = play(c, 300, 300); d = date.fromisoformat(s["last_date"])
        e.decide(s, "reject", d); self.assertEqual(s["proposals"][-1]["status"], "rejected")
        with self.assertRaises(ValueError): e.decide(s, "approve", d)

    def test_bad_data_stops(self):
        c = prices(); d = date.fromisoformat(c[499][0]); s = play(c, 300, 499); before = copy.deepcopy(s)
        bad = c[:499] + [(c[499][0], c[498][1] * .1)]
        for x, t in ((bad, d), (c[:499] + [(c[499][0], float("nan"))], d), (c[:500], d + timedelta(30)), (c[:100], d),
                     (c[:498] + [(c[498][0], c[498][1] * 1.02), c[499]], d)):
            with self.assertRaises(ValueError): e.update(s, x, t)
        self.assertEqual(s, before)

    def test_tax_and_cost(self):
        a = e.new_account(); e.trade(a, 1.0, 100, "2024-01-01"); e.trade(a, 0.0, 200, "2024-06-01")
        n = e.START / 100.2; gain = n * (199.6 - 100.2)
        self.assertAlmostEqual(a["cash"], n * 199.6 - .2 * gain, places=4)


if __name__ == "__main__":
    unittest.main()
