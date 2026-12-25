"""Stock research report: every number has a source and a date, or says "Not found".

Usage:  python stock_report.py RELIANCE.NS      (NSE)
        python stock_report.py 500325.BO        (BSE)
        python stock_report.py AAPL             (US)

It only reads data. It cannot place orders and gives no buy or sell advice.
"""
import argparse
import html
import json
import math
import re
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

SOURCE = "Yahoo Finance via yfinance"


def fact(name, value=None, unit="", as_of=None, how="", why=""):
    """One line of the report. A missing or non-finite value is never replaced by a guess."""
    if value is not None and not math.isfinite(float(value)):
        value, why = None, why or "the source returned no usable number"
    ok = value is not None
    return {"name": name, "value": float(value) if ok else None, "unit": unit,
            "as_of": str(as_of) if as_of is not None else None, "how": how,
            "source": SOURCE if ok else None,
            "status": "ok" if ok else "Not found",
            "why": "" if ok else (why or "the source did not provide it")}


# ---------- prices ----------

def clean_prices(df):
    if df is None or df.empty or "Close" not in df:
        return pd.Series(dtype=float)
    s = df["Close"].dropna()
    s.index = pd.to_datetime([d.date() for d in s.index])
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s[s > 0]


def price_return(s, years, end=None):
    """Return (percent, start day, end day), or None if history doesn't reach back far enough."""
    if s.empty:
        return None
    s = s[:end] if end is not None else s
    if s.empty:
        return None
    last = s.index[-1]
    target = last - pd.DateOffset(years=years)
    before = s[:target]
    if before.empty or (target - before.index[-1]).days > 10:
        return None
    return (s.iloc[-1] / before.iloc[-1] - 1) * 100, before.index[-1].date(), last.date()


def price_facts(s, bench, bench_name, cur):
    if s.empty:
        return [fact("Last close", why="no price history was returned")]
    last = s.index[-1].date()
    out = [fact("Last close", s.iloc[-1], cur, last, "last daily close")]
    for y in (1, 3, 5):
        r = price_return(s, y)
        out.append(fact(f"{y}-year price change", r[0], "%", r[2],
                        f"close on {r[2]} against {r[1]}, dividends excluded") if r else
                   fact(f"{y}-year price change", why="price history is too short"))
    b = price_return(bench, 1, s.index[-1])
    out.append(fact(f"{bench_name}, 1-year change", b[0], "%", b[2],
                    f"index on {b[2]} against {b[1]}, dividends excluded") if b else
               fact(f"{bench_name}, 1-year change", why="index history was not available"))
    if len(s) >= 200:
        avg = s.iloc[-200:].mean()
        out.append(fact("Price against 200-day average", (s.iloc[-1] / avg - 1) * 100, "%", last,
                        "last close against the mean of the last 200 closes"))
    else:
        out.append(fact("Price against 200-day average", why="fewer than 200 trading days"))
    year = s[s.index[-1] - pd.DateOffset(years=1):]
    if price_return(s, 1):
        out.append(fact("Volatility, 1 year", year.pct_change().dropna().std() * math.sqrt(252) * 100,
                        "%", last, "standard deviation of daily returns x sqrt(252)"))
    else:
        out.append(fact("Volatility, 1 year", why="price history is too short"))
    out.append(fact("Largest fall from a peak", (s / s.cummax() - 1).min() * 100, "%", last,
                    f"worst peak-to-trough close since {s.index[0].date()}"))
    return out


# ---------- company accounts ----------

def row(df, *names):
    """First matching line of a statement, newest period first, blanks removed."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    for n in names:
        if n in df.index:
            r = pd.to_numeric(df.loc[n], errors="coerce").dropna()
            if len(r):
                r.index = pd.to_datetime(r.index)
                return r.sort_index(ascending=False)
    return pd.Series(dtype=float)


def at(series, day):
    return float(series[day]) if day in series.index else None


def ratio(name, a, b, day, unit, how, scale=1.0, positive_base=True):
    if a is None or b is None:
        return fact(name, why="one of the two inputs is missing for the same year")
    if b == 0 or (positive_base and b < 0):
        return fact(name, why="the base figure is zero or negative, so this ratio has no meaning")
    return fact(name, a / b * scale, unit, day.date(), how)


def account_facts(inc, bal, cf, cur, financial):
    rev, net = row(inc, "Total Revenue"), row(inc, "Net Income", "Net Income Common Stockholders")
    eq, debt = row(bal, "Stockholders Equity", "Common Stock Equity"), row(bal, "Total Debt")
    fcf = row(cf, "Free Cash Flow")
    if rev.empty and net.empty:
        return [fact("Annual accounts", why="no annual income statement was returned")], None
    day = (rev if not rev.empty else net).index[0]
    out = []

    def latest(name, s, how):
        v = at(s, day)
        out.append(fact(name, v, cur, day.date(), how) if v is not None else
                   fact(name, why=f"not reported for the year to {day.date()}"))

    def growth(name, s):
        prev = [d for d in s.index if 350 <= (day - d).days <= 380]
        if at(s, day) is None or not prev:
            out.append(fact(name, why="two consecutive full years are not available"))
        elif s[prev[0]] <= 0:
            out.append(fact(name, why="the earlier year was zero or a loss, so growth has no meaning"))
        else:
            out.append(fact(name, (s[day] / s[prev[0]] - 1) * 100, "%", day.date(),
                            f"year to {day.date()} against year to {prev[0].date()}"))

    latest("Revenue", rev, "annual income statement")
    growth("Revenue growth", rev)
    latest("Net profit", net, "annual income statement")
    growth("Net profit growth", net)
    out.append(ratio("Net profit margin", at(net, day), at(rev, day), day, "%", "net profit / revenue", 100))
    out.append(ratio("Return on equity", at(net, day), at(eq, day), day, "%",
                     "net profit / year-end shareholders' equity", 100))
    if financial:
        why = "not meaningful for banks and other financial companies"
        out += [fact("Debt to equity", why=why), fact("Free cash flow", why=why)]
    else:
        out.append(ratio("Debt to equity", at(debt, day), at(eq, day), day, "x", "total debt / shareholders' equity"))
        latest("Free cash flow", fcf, "annual cash flow statement")
    return out, day.date()


def pe_fact(price, qinc, price_cur, acct_cur, splits):
    name = "Price to earnings, last 4 quarters"
    if price.empty:
        return fact(name, why="no price")
    if not price_cur or not acct_cur or price_cur != acct_cur:
        return fact(name, why=f"price is in {price_cur or 'an unknown currency'} but accounts are in "
                              f"{acct_cur or 'an unknown currency'}")
    eps = row(qinc, "Diluted EPS", "Basic EPS").iloc[:4]
    if len(eps) < 4 or not all(80 <= (a - b).days <= 100 for a, b in zip(eps.index, eps.index[1:])):
        return fact(name, why="four consecutive quarters of earnings per share are not available")
    last = price.index[-1]
    if (last - eps.index[0]).days > 200:
        return fact(name, why="the latest quarterly earnings are too old")
    if any(pd.Timestamp(d.date()) > eps.index[-1] - pd.Timedelta(days=95) for d in splits):
        return fact(name, why="a split or bonus issue in this period may make earnings per share inconsistent")
    total = float(eps.sum())
    if total <= 0:
        return fact(name, why="the company made a loss over these four quarters")
    return fact(name, price.iloc[-1] / total, "x", last.date(),
                f"last close / {total:.2f} earnings per share, four quarters to {eps.index[0].date()}")


# ---------- checks ----------

def run_checks(facts, price, bal, year_end, yahoo_pe, today):
    out = []
    if not price.empty:
        age = (today - price.index[-1].date()).days
        out.append((age <= 5, f"Last price is {age} day(s) old"))
        jump = price.pct_change().abs().max()
        if pd.notna(jump):
            out.append((jump <= 0.35, f"Largest one-day price move is {jump * 100:.1f}%"
                        + ("" if jump <= 0.35 else "; check for a data error, split or demerger")))
    if year_end:
        months = (today - year_end).days / 30.44
        out.append((months <= 16, f"Latest annual accounts are {months:.0f} months old"))
    a = row(bal, "Total Assets")
    l = row(bal, "Total Liabilities Net Minority Interest")
    e = row(bal, "Total Equity Gross Minority Interest")
    if len(a) and at(l, a.index[0]) is not None and at(e, a.index[0]) is not None and a.iloc[0]:
        gap = abs(a.iloc[0] - at(l, a.index[0]) - at(e, a.index[0])) / abs(a.iloc[0])
        out.append((gap < 0.01, f"Assets against liabilities plus equity differ by {gap * 100:.2f}%"))
    else:
        out.append((None, "Balance sheet could not be checked: a total is missing"))
    pe = next((f["value"] for f in facts if f["name"].startswith("Price to earnings")), None)
    if pe and yahoo_pe:
        gap = abs(pe / yahoo_pe - 1)
        out.append((gap <= 0.1, f"P/E here is {pe:.1f}; Yahoo shows {yahoo_pe:.1f}"))
    else:
        out.append((None, "P/E could not be compared with Yahoo's own figure"))
    return [{"result": "Not checked" if ok is None else "Pass" if ok else "Warning", "detail": d} for ok, d in out]


def official_checks(symbol, accounts, saved):
    """Compare the source's figures with ones copied from the company's own filing."""
    o = saved.get(symbol)
    if not o:
        return [{"result": "Not checked", "detail": "No official company figures are saved for this stock, "
                 "so its accounts rest on one source"}]
    out, by_name = [], {f["name"]: f for f in accounts}
    for name, crore in o["crore"].items():
        f = by_name.get(name)
        if not f or f["value"] is None:
            out.append({"result": "Not checked", "detail": f"{name}: missing here, official figure is {crore:,} crore"})
        elif f["as_of"] != o["year_end"] or f["unit"] != o["currency"]:
            out.append({"result": "Not checked", "detail": f"{name}: year or currency differs from the saved official figure"})
        else:
            gap = abs(f["value"] / (crore * 1e7) - 1) * 100
            out.append({"result": "Pass" if gap <= 0.5 else "Warning",
                        "detail": f"{name}: {f['value'] / 1e7:,.0f} crore here, {crore:,} crore in {o['source']} "
                                  f"({gap:.2f}% apart)"})
    return out


def one_off_check(inc):
    """Warn when a sold or demerged business makes up a large part of the year's profit."""
    net = row(inc, "Net Income", "Net Income Common Stockholders")
    gone = row(inc, "Net Income Discontinuous Operations")
    if net.empty:
        return []
    v = at(gone, net.index[0])
    if not v or abs(v) < 0.05 * abs(net.iloc[0]):
        return []
    return [{"result": "Warning", "detail": f"Net profit includes {v / 1e7:,.0f} crore from a business that was sold or "
             "split off. Profit growth, margin, return on equity and P/E may be distorted"}]


def news_items(raw):
    out = []
    for n in raw or []:
        c = (n or {}).get("content") or {}
        url = ((c.get("canonicalUrl") or {}).get("url")) or ""
        if c.get("title") and c.get("pubDate") and re.match(r"https?://", url):
            out.append({"title": c["title"], "date": str(c["pubDate"])[:10], "url": url,
                        "publisher": (c.get("provider") or {}).get("displayName") or "Unknown publisher"})
    return out[:8]


# ---------- build ----------

def build(symbol, yf, today=None, saved=None, bench=None):
    today = today or date.today()
    problems = []

    def get(label, fn):
        try:
            return fn()
        except Exception as e:  # report the failure instead of hiding it
            problems.append(f"{label}: {type(e).__name__}: {str(e)[:120]}")
            return None

    t = yf.Ticker(symbol)
    hist = get("Prices", lambda: t.history(period="10y", auto_adjust=False))
    price = clean_prices(hist)
    if price.empty:
        raise SystemExit(f"No prices found for {symbol}. Check the symbol (NSE needs .NS, BSE needs .BO) "
                         f"and your internet connection.\n" + "\n".join(problems))
    indian = symbol.endswith((".NS", ".BO"))
    b_symbol, b_name = ("^NSEI", "Nifty 50") if indian else ("^GSPC", "S&P 500")
    if bench is None:
        bench = clean_prices(get(b_name, lambda: yf.Ticker(b_symbol).history(period="10y", auto_adjust=False)))
    info = get("Company details", lambda: t.info) or {}
    inc = get("Annual income statement", lambda: t.income_stmt)
    bal = get("Annual balance sheet", lambda: t.balance_sheet)
    cf = get("Annual cash flow", lambda: t.cashflow)
    qinc = get("Quarterly income statement", lambda: t.quarterly_income_stmt)
    news = news_items(get("News", lambda: t.news))
    cur, acct = info.get("currency"), info.get("financialCurrency")
    splits = [] if "Stock Splits" not in hist else list(hist.index[hist["Stock Splits"].fillna(0) != 0])
    prices = price_facts(price, bench, b_name, cur or "currency unknown")
    accounts, year_end = account_facts(inc, bal, cf, acct or "currency unknown",
                                       info.get("sector") == "Financial Services")
    value = [pe_fact(price, qinc, cur, acct, splits)]
    y_pe = info.get("trailingPE")
    y_pe = float(y_pe) if isinstance(y_pe, (int, float)) and math.isfinite(y_pe) and y_pe > 0 else None
    return {"symbol": symbol, "company": info.get("longName") or symbol,
            "sector": info.get("sector") or "Not found", "industry": info.get("industry") or "Not found",
            "generated": datetime.now().astimezone().isoformat(timespec="minutes"), "source": SOURCE,
            "sections": {"Price": prices, "Company accounts": accounts, "Valuation": value},
            "checks": official_checks(symbol, accounts, saved or {}) + one_off_check(inc) + run_checks(value, price, bal, year_end, y_pe, today),
            "news": news, "problems": problems}


def show(f):
    v, u = f["value"], f["unit"]
    if v is None:
        return "Not found"
    if u == "%":
        return f"{v:+.1f}%" if re.search("change|growth|against|fall", f["name"]) else f"{v:.1f}%"
    if u == "x":
        return f"{v:.2f}x"
    if u == "INR" and abs(v) >= 1e7:
        return f"INR {v / 1e7:,.0f} crore"
    if abs(v) >= 1e9:
        return f"{u} {v / 1e9:,.2f} billion"
    return f"{u} {v:,.2f}"


def render(r):
    e = lambda s: html.escape(str(s), quote=True)
    body = ""
    for title, facts in r["sections"].items():
        rows = "".join(f'<tr class="{"" if f["value"] is not None else "nf"}"><th>{e(f["name"])}</th><td><b>{e(show(f))}</b></td>'
                       f'<td>{e(f["as_of"] or "")}</td><td>{e(f["how"] or f["why"])}</td></tr>' for f in facts)
        body += (f"<h2>{e(title)}</h2><div class=s><table><thead><tr><th>Measure<th>Value<th>Date<th>How, or why it is missing"
                 f"</tr></thead><tbody>{rows}</tbody></table></div>")
    checks = "".join(f'<li><b class="{e(c["result"].split()[0].lower())}">{e(c["result"])}</b> {e(c["detail"])}</li>' for c in r["checks"])
    news = "".join(f'<li><a href="{e(n["url"])}">{e(n["title"])}</a><br><small>{e(n["publisher"])}, {e(n["date"])}</small></li>'
                   for n in r["news"]) or "<li>Not found</li>"
    probs = "<h2>Data that failed to load</h2><ul>" + "".join(f"<li>{e(p)}</li>" for p in r["problems"]) + "</ul>" if r["problems"] else ""
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{e(r["symbol"])} research report</title><style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:960px;margin:32px auto;padding:0 16px;color:#111;background:#fff}}
h1{{margin:0;font-size:36px;line-height:1.1}}h2{{margin:36px 0 8px}}table{{border-collapse:collapse;width:100%}}
th,td{{text-align:left;padding:9px 14px 9px 0;border-bottom:1px solid #ddd;vertical-align:top}}thead th{{color:#555;font-size:14px}}
td:nth-child(2),td:nth-child(3){{white-space:nowrap}}tbody th{{font-weight:500}}.nf td{{color:#777}}.s{{overflow-x:auto}}li{{margin:8px 0}}
small{{color:#555}}.pass{{color:#087443}}.warning{{color:#b42318}}.not{{color:#666}}</style>
<h1>{e(r["company"])}</h1><p>{e(r["symbol"])} | {e(r["sector"])} | {e(r["industry"])}<br>
<small>Made {e(r["generated"])}. All figures from {e(r["source"])}.</small></p>
<h2>Data checks</h2><ul>{checks}</ul>{body}{probs}
<h2>Recent headlines</h2><p><small>Listed as published. Not read, summarised or verified.</small></p><ul>{news}</ul>
<p><small>For learning and research. Not investment advice. Confirm key figures in the company's own exchange filings.</small></p></html>"""


def valid_symbol(text):
    s = text.strip().upper()
    return s if re.fullmatch(r"[A-Z0-9&.\-^=]{1,25}", s) else None


def official_figures():
    ref = Path(__file__).with_name("official.json")
    return json.loads(ref.read_text(encoding="utf-8")) if ref.exists() else {}


def save(r, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{re.sub(r'[^A-Z0-9]+', '_', r['symbol'])}_{date.today()}"
    page, data = out / f"{stem}.html", out / f"{stem}.json"
    page.write_text(render(r), encoding="utf-8")
    data.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    return page, data


def main():
    p = argparse.ArgumentParser(description="Make a sourced stock research report.")
    p.add_argument("symbol", help="for example RELIANCE.NS, 500325.BO or AAPL")
    p.add_argument("--out", default="reports", help="folder for the report")
    a = p.parse_args()
    symbol = valid_symbol(a.symbol)
    if not symbol:
        sys.exit("That does not look like a stock symbol.")
    import yfinance as yf
    r = build(symbol, yf, saved=official_figures())
    page, data = save(r, a.out)
    facts = [f for s in r["sections"].values() for f in s]
    print(f"{r['company']}: {sum(f['value'] is not None for f in facts)} of {len(facts)} figures found, "
          f"{sum(c['result'] == 'Warning' for c in r['checks'])} warning(s).\nReport: {page.resolve()}\nData:   {data.resolve()}")


if __name__ == "__main__":
    main()
