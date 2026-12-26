"""Start gate for the afternoon job (runs before bot/run.py, changes no trading rule).

GitHub starts scheduled runs hours late and a job may run at most 6 hours. So:
- inside run.py's window (close-5h .. close-3min): go now, run.py waits for 15:50;
- a little earlier: sleep until the window opens, then go;
- much earlier: sleep up to 5.5 h, then start a fresh copy of this workflow
  (workflow_dispatch, mode=afternoon, allowed with GITHUB_TOKEN) and stop.
The fresh copy is then close enough to go. No market day -> go (run.py says so).
"""
import datetime as dt
import os
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
WINDOW = dt.timedelta(hours=5)        # must match the window start in bot/run.py
BUDGET = 340                          # minutes one job may spend waiting (timeout 355)
MAX_SLEEP = 330                       # minutes a hand-over job sleeps at most


def decide(now, close):
    """('go', seconds to sleep first) or ('relay', seconds to sleep before handing over)."""
    if close is None:
        return "go", 0
    start, trade = close - WINDOW, close - dt.timedelta(minutes=10)
    if now >= start:
        return "go", 0
    left = (trade - now).total_seconds() / 60
    if left <= BUDGET:
        return "go", (start - now).total_seconds() + 60
    return "relay", min(left - BUDGET + 5, MAX_SLEEP) * 60


def market_close(day):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
    from alpaca import Alpaca
    cal = Alpaca().calendar(day.isoformat(), day.isoformat())
    if not cal or cal[0]["date"] != day.isoformat():
        return None
    return dt.datetime.combine(day, dt.time.fromisoformat(cal[0]["close"]), NY)


def main():
    now = dt.datetime.now(NY)
    try:
        close = market_close(now.date())
    except Exception as e:                       # calendar not reachable: behave as before
        print(f"gate: calendar failed ({e}); go", flush=True)
        close = None
    what, secs = decide(now, close)
    say = lambda m: print(f"[{dt.datetime.now(NY):%Y-%m-%d %H:%M} NY] gate: {m}", flush=True)
    if secs > 0:
        say(f"{'wait' if what == 'go' else 'too early, sleep'} {secs / 60:.0f} min")
        time.sleep(secs)
    if what == "relay":
        say("handing over to a fresh run (workflow_dispatch mode=afternoon)")
        subprocess.run(["gh", "workflow", "run", "trade.yml", "--ref", "main", "-f", "mode=afternoon"], check=True)
    else:
        say("go")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"go={'true' if what == 'go' else 'false'}\n")


if __name__ == "__main__":
    main()
