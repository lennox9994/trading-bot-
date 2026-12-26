"""Offline test of scripts/gate.py: whenever GitHub starts the afternoon job on a
trading day, the chain of runs reaches 15:50 New York without any job running past
its time limit. Run: python tests/test_gate.py"""
import datetime as dt
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import gate

NY = gate.NY
src = open(os.path.join(ROOT, "bot", "run.py")).read()
assert "close_t - dt.timedelta(hours=5) <= now" in src, "run.py window changed: update gate.WINDOW"
wf = open(os.path.join(ROOT, ".github", "workflows", "trade.yml")).read()
limit = int(re.search(r"timeout-minutes: (\d+)", wf).group(1))
assert limit <= 360

day = dt.date(2026, 12, 28)
for close_hhmm in ("16:00", "13:00"):                    # normal day and early close
    close = dt.datetime.combine(day, dt.time.fromisoformat(close_hhmm), NY)
    trade = close - dt.timedelta(minutes=10)
    t = dt.datetime.combine(day, dt.time(0, 0), NY)
    while t < close - dt.timedelta(minutes=3):
        now, hops = t, 0
        while True:
            what, secs = gate.decide(now, close)
            if what == "go":
                wait = secs + max(0, (trade - (now + dt.timedelta(seconds=secs))).total_seconds())
                assert wait / 60 + 5 <= limit, (t, now, wait / 60)
                assert now + dt.timedelta(seconds=secs) >= close - gate.WINDOW or now >= close - gate.WINDOW
                break
            assert secs / 60 + 5 <= limit and secs > 0
            now += dt.timedelta(seconds=secs, minutes=3)    # fresh run starts a few minutes later
            hops += 1
            assert hops <= 4, t
        t += dt.timedelta(minutes=7)
assert gate.decide(dt.datetime.combine(day, dt.time(9), NY), None) == ("go", 0)
print("OK: start gate reaches 15:50 from any start time, every job under the time limit")
