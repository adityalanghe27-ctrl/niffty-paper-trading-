"""Paper trading with fake money. Runs once a day. It has no broker connection and cannot place real orders.

Accounts, each starting with Rs 1,00,000 of fake money:
  hold  buys the Nifty 50 once and keeps it
  cash  Rule A: 100% invested above the 200-day average at month-end, otherwise all cash
  half  Rule C: 100% invested above the 200-day average at month-end, otherwise 50%
  mine  follows Rule C, but only trades the owner approves

A month-end signal is acted on at the next trading day's close. An approved trade fills at the close of
the first trading day after the day of approval. Nothing is ever filled at a price that was already known.
"""
import argparse
import json
import math
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / "site" / "state.json"
START = 100000.0
COST, DIVIDEND, CASH_RATE = 0.002, 0.012, 0.05          # assumptions
SHORT_TAX, LONG_TAX, INCOME_TAX = 0.20, 0.125, 0.30      # simplified; no exemption, surcharge or cess
LOW = {"cash": 0.0, "half": 0.5, "mine": 0.5}
AVG = 200


def new_account():
    return {"cash": START, "lots": [], "loss": 0.0, "target": 0.0}


def units(a):
    return sum(x["n"] for x in a["lots"])


def value(a, px):
    return a["cash"] + units(a) * px


def accrue(a, prev_px):
    a["cash"] *= 1 + CASH_RATE * (1 - INCOME_TAX) / 252
    a["cash"] += units(a) * prev_px * DIVIDEND * (1 - INCOME_TAX) / 252


def trade(a, target, px, day):
    """Move the account to `target` (share of value in the index) at today's close. Returns the amount traded."""
    held = units(a) * px
    want = target * value(a, px)
    a["target"] = target
    if want > held:
        spend = min(want - held, a["cash"])
        if spend > 0:
            paid = px * (1 + COST)
            a["lots"].append({"n": spend / paid, "paid": paid, "d": day})
            a["cash"] -= spend
        return spend
    left, tax, net = (held - want) / px, 0.0, px * (1 - COST)
    while left > 1e-9 and a["lots"]:
        lot = a["lots"][0]
        k = min(lot["n"], left)
        gain = k * (net - lot["paid"])
        if gain < 0:
            a["loss"] -= gain
        else:
            used = min(a["loss"], gain)
            a["loss"] -= used
            long = (date.fromisoformat(day) - date.fromisoformat(lot["d"])).days > 365
            tax += (gain - used) * (LONG_TAX if long else SHORT_TAX)
        a["cash"] += k * net
        lot["n"] -= k
        left -= k
        if lot["n"] <= 1e-9:
            a["lots"].pop(0)
    a["cash"] -= tax
    return held - want


def signal(closes, i):
    """Signal from the last close before day i, if day i starts a new month."""
    if i < AVG or closes[i][0][:7] == closes[i - 1][0][:7]:
        return None
    return reading(closes, i - 1)


def reading(closes, j):
    avg = sum(p for _, p in closes[j - AVG + 1:j + 1]) / AVG
    return {"date": closes[j][0], "above": closes[j][1] > avg, "gap": closes[j][1] / avg - 1}


def last_signal(closes):
    for i in range(len(closes) - 1, AVG - 1, -1):
        s = signal(closes, i)
        if s:
            return s
    raise ValueError("not enough price history for a signal")


def check(closes, state, today):
    """Stop, and leave the saved record alone, if the price data looks wrong."""
    if len(closes) < AVG + 30:
        raise ValueError(f"only {len(closes)} days of prices")
    days = [d for d, _ in closes]
    if days != sorted(set(days)):
        raise ValueError("dates are repeated or out of order")
    if any(not math.isfinite(p) or p <= 0 for _, p in closes):
        raise ValueError("a price is missing or not positive")
    for (_, a), (d, b) in zip(closes[-40:], closes[-39:]):
        if abs(b / a - 1) > 0.15:
            raise ValueError(f"a one-day move of {b / a - 1:.0%} on {d} looks like a data error")
    if days[-1] > today.isoformat():
        raise ValueError("a price is dated in the future")
    if (today - date.fromisoformat(days[-1])).days > 7:
        raise ValueError(f"latest price is old: {days[-1]}")
    if state:
        known = dict(closes).get(state["last_date"])
        if known is None:
            raise ValueError(f"no price for {state['last_date']}, the last day already processed")
        if abs(known / state["last_close"] - 1) > 0.005:
            raise ValueError(f"the source changed its price for {state['last_date']}")


def propose(state, target, sig, day):
    for p in state["proposals"]:
        if p["status"] in ("waiting", "approved"):
            p["status"] = "replaced"
    state["proposals"].append({"id": len(state["proposals"]) + 1, "made": day, "target": target,
                               "signal": sig, "status": "waiting"})


def record(state, day, px):
    state["history"].append({"d": day, **{k: round(value(a, px), 2) for k, a in state["accounts"].items()}})


def begin(closes):
    day, px = closes[-1]
    sig = last_signal(closes)
    s = {"start": day, "last_date": day, "last_close": px, "signal": sig, "history": [], "trades": [], "proposals": [],
         "accounts": {k: new_account() for k in ("hold", "cash", "half", "mine")},
         "due": {"hold": 1.0, "cash": 1.0 if sig["above"] else LOW["cash"], "half": 1.0 if sig["above"] else LOW["half"]}}
    propose(s, 1.0 if sig["above"] else LOW["mine"], sig, day)
    record(s, day, px)
    return s


def step(s, closes, i):
    day, px = closes[i]
    for a in s["accounts"].values():
        accrue(a, closes[i - 1][1])

    def do(name, target):
        amount = trade(s["accounts"][name], target, px, day)
        s["trades"].append({"d": day, "account": name, "target": target, "amount": round(amount, 2)})

    sig = signal(closes, i)
    if sig:
        s["signal"] = sig
        for k in ("cash", "half"):
            t = 1.0 if sig["above"] else LOW[k]
            if t != s["due"].get(k, s["accounts"][k]["target"]):
                s["due"][k] = t
    for name, target in list(s["due"].items()):
        do(name, target)
    s["due"] = {}
    for p in s["proposals"]:
        if p["status"] == "approved" and p["decided"] < day:
            do("mine", p["target"])
            p["status"], p["filled"] = "filled", day
    if sig:
        t = 1.0 if sig["above"] else LOW["mine"]
        open_ = [p for p in s["proposals"] if p["status"] in ("waiting", "approved")]
        if open_ and t != open_[-1]["target"] and t == s["accounts"]["mine"]["target"]:
            open_[-1]["status"] = "replaced"
        elif t != (open_[-1]["target"] if open_ else s["accounts"]["mine"]["target"]):
            propose(s, t, sig, day)
    s["last_date"], s["last_close"] = day, px
    record(s, day, px)


def decide(s, decision, today):
    waiting = [p for p in s["proposals"] if p["status"] == "waiting"]
    if not waiting:
        raise ValueError("there is no trade waiting for a decision")
    waiting[-1]["status"] = "approved" if decision == "approve" else "rejected"
    # Dated no earlier than the last processed close, so it can only fill at a later one.
    waiting[-1]["decided"] = max(today.isoformat(), s["last_date"])


def update(state, closes, today, decision=None):
    """Process unseen days first, then the decision, so an approval can never reach back in time."""
    check(closes, state, today)
    if state is None:
        state = begin(closes)
    else:
        first = [d for d, _ in closes].index(state["last_date"]) + 1
        for i in range(first, len(closes)):
            step(state, closes, i)
    if decision:
        decide(state, decision, today)
    return state


def india_now():
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def fetch(now):
    import yfinance as yf
    h = yf.Ticker("^NSEI").history(period="3y", auto_adjust=False)["Close"].dropna()
    out = [(d.date().isoformat(), float(p)) for d, p in h.items()]
    # A close is only final after the market shuts at 15:30 India time.
    if out and out[-1][0] == now.date().isoformat() and (now.hour, now.minute) < (16, 0):
        out.pop()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decision", choices=["none", "approve", "reject"], default="none")
    a = ap.parse_args()
    now = india_now()
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else None
    state = update(state, fetch(now), now.date(), None if a.decision == "none" else a.decision)
    state["updated"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    state["repo"] = os.environ.get("GITHUB_REPOSITORY", "")
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1, allow_nan=False), encoding="utf-8")
    tmp.replace(STATE)
    print(f"Up to date to {state['last_date']}.", state["history"][-1])


if __name__ == "__main__":
    try:
        main()
    except ValueError as e:
        sys.exit(f"Stopped, record unchanged: {e}")
