"""Today's Leaders list for the owner's fake-money account: the top 40 by the ranking in methods.py, on the newest day.

The list is locked with a one-time certificate that the owner's private run hands over, so no share name is ever printed here.
Usage: leaders.py YYYY-MM-DD   stops if that is not the newest day with prices. Needs CERT in the environment.
"""
import json
import os
import subprocess
import sys
import tempfile
import numpy as np
import market as m
import methods as z


def top(o, p, ix, n=40):
    score, big = z.ranking(o, p, ix)
    s = len(ix) - 1
    x = np.where(np.isnan(score[s]), -np.inf, score[s])
    names = list(o["Close"].columns)
    return [[names[j].removesuffix(".NS"), round(float(p["close"][s, j]), 2)] for j in np.argsort(-x)[:n] if np.isfinite(x[j])], int(big[s].sum())


def seal(data, cert):
    if "BEGIN CERTIFICATE" not in cert:
        raise SystemExit("Stopped: no certificate, so nothing can be locked")
    with tempfile.NamedTemporaryFile("w", suffix=".pem") as f:
        f.write(cert)
        f.flush()
        r = subprocess.run(["openssl", "cms", "-encrypt", "-aes256", "-binary", "-outform", "PEM", f.name], input=json.dumps(data).encode(), capture_output=True)
    if r.returncode:
        raise SystemExit("Stopped: the certificate could not be used")
    return r.stdout.decode()


def main(day):
    cert = os.environ.get("CERT", "")
    seal({}, cert)                              # fail early, before the long download
    names = m.symbols()
    o, ix = m.download(names)
    if o["Close"].shape[1] < .95 * len(names):
        raise SystemExit("Stopped: too many prices are missing")
    if str(ix.index[-1].date()) != day:
        raise SystemExit(f"Stopped: newest prices are from {ix.index[-1].date()}, not {day}")
    today = float(o["Close"].iloc[-1].notna().mean())
    if today < .9:
        raise SystemExit(f"Stopped: only {100 * today:.0f}% of shares have a price for {day}")
    t, big = top(o, m.prepare(o), ix)
    if len(t) < 40 or big < 190:
        raise SystemExit("Stopped: the list is too short")
    open("leaders.pem", "w").write(seal(dict(day=day, nifty=round(float(ix.iloc[-1]), 2), top=t), cert))
    print("DONE", day, len(t), "shares, from", big)


if __name__ == "__main__":
    main(sys.argv[1])
