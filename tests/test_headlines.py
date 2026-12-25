import sys, unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import headlines as h

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
item = lambda t, u, d: f"<item><title>{t}</title><link>{u}</link><pubDate>{d}</pubDate></item>"


class T(unittest.TestCase):
    def test_parse(self):
        raw = ("<rss><channel>" + item("Good &amp;amp; new", "https://www.x.com/a", "Fri, 25 Dec 2026 15:30:00 +0530")
               + item("No zone", "http://x.com/b", "Fri, 25 Dec 2026 15:00:00")
               + item("Other site", "https://evilx.com/c", "Fri, 25 Dec 2026 15:30:00 +0530")
               + item("Script", "javascript:alert(1)", "Fri, 25 Dec 2026 15:30:00 +0530")
               + item("Old", "https://x.com/d", "Mon, 21 Dec 2026 15:30:00 +0530")
               + item("Future", "https://x.com/e", "Sat, 26 Dec 2026 15:30:00 +0530")
               + item("No date", "https://x.com/f", "") + "</channel></rss>").encode()
        r = h.parse(raw, "X", "x.com", NOW)
        self.assertEqual([(x["t"], x["u"], x["at"]) for x in r],
                         [("Good & new", "https://www.x.com/a", "2026-12-25T10:00:00Z"), ("No zone", "https://x.com/b", "2026-12-25T09:30:00Z")])
        self.assertEqual(len(h.merge([r, r])), 2)

    def test_entities_refused(self):
        with self.assertRaises(ValueError):
            h.parse(b'<!DOCTYPE a [<!ENTITY b "c">]><rss/>', "X", "x.com", NOW)


if __name__ == "__main__":
    unittest.main()
