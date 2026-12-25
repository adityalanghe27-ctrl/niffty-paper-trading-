"""Collect the newest market headlines from publishers' own RSS feeds. No analysis: title, source, time and link only."""
import html, json, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

FEEDS = [  # name, feed, site its links must belong to
    ("Economic Times", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", "indiatimes.com"),
    ("Mint", "https://www.livemint.com/rss/markets", "livemint.com"),
    ("BusinessLine", "https://www.thehindubusinessline.com/markets/feeder/default.rss", "thehindubusinessline.com"),
    ("CNBC TV18", "https://www.cnbctv18.com/commonfeeds/v1/cne/rss/market.xml", "cnbctv18.com"),
    ("Reserve Bank of India", "https://www.rbi.org.in/pressreleases_rss.xml", "rbi.org.in"),
    ("SEBI", "https://www.sebi.gov.in/sebirss.xml", "sebi.gov.in"),
]
IST = timezone(timedelta(hours=5, minutes=30))
HOURS, PER_SOURCE, TOTAL = 48, 15, 50


def when(text):
    """RSS time as UTC. A time without a zone is India time. None if it cannot be read."""
    text = (text or "").strip()
    d = None
    try:
        d = parsedate_to_datetime(text)
    except (ValueError, TypeError):
        for f in ("%Y-%m-%dT%H:%M:%S%z", "%a, %d %b %Y %H:%M:%S", "%d %b, %Y %z", "%d %b, %Y"):
            try:
                d = datetime.strptime(text, f)
                break
            except ValueError:
                pass
    if d is None:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=IST)).astimezone(timezone.utc)


def parse(raw, name, site, now):
    """Items with a title, an https link to the publisher's own site and a known, recent time."""
    if b"<!ENTITY" in raw:
        raise ValueError("feed defines entities")
    out = []
    for i in ET.fromstring(raw).iter("item"):
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(i.findtext("title") or ""))).strip()
        u = re.sub(r"^http://", "https://", (i.findtext("link") or "").strip())
        d, host = when(i.findtext("pubDate")), urlparse(u).hostname or ""
        ours = host == site or host.endswith("." + site)
        if t and u.startswith("https://") and ours and d and now - timedelta(hours=HOURS) <= d <= now + timedelta(minutes=10):
            out.append({"t": t[:200], "u": u, "src": name, "at": min(d, now).strftime("%Y-%m-%dT%H:%M:%SZ")})
    return sorted(out, key=lambda x: x["at"], reverse=True)[:PER_SOURCE]


def merge(lists):
    seen, out = set(), []
    for x in sorted((x for l in lists for x in l), key=lambda x: x["at"], reverse=True):
        k = re.sub(r"\W+", "", x["t"].lower())
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out[:TOTAL]


def main(path):
    now, got, failed = datetime.now(timezone.utc), [], []
    for name, url, site in FEEDS:
        try:
            q = urllib.request.Request(url, headers={"User-Agent": "StillwaterHeadlines/1.0", "Accept": "application/rss+xml, application/xml"})
            with urllib.request.urlopen(q, timeout=20) as r:
                raw = r.read(3_000_000)
            items = parse(raw, name, site, now)
            got.append(items)
            print(name, "ok,", len(items), "recent of", raw.count(b"<item"))
        except Exception as e:
            failed.append(name)
            print(name, "FAILED", type(e).__name__, str(e)[:120])
    if not got:
        sys.exit("No feed could be read. The last headlines were kept.")
    out = {"checked": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "failed": failed, "items": merge(got)}
    open(path, "w").write(json.dumps(out, ensure_ascii=False))
    print(len(out["items"]), "headlines")


if __name__ == "__main__":
    main(sys.argv[1])
