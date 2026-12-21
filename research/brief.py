"""The morning brief (paper, Section VI-C, Listing 11): one file the operator reads.

    python research/brief.py            # writes journal/briefs/<UTC date>.json and prints it

Research: ideas tested and approved in the last 24 h, the gate that killed most
ideas in the last 7 days, the trial count N. Live: the bots' value and P&L from the
public dashboard, the age of the newest daily close, the kill switch, and every
registry entry that waits for the operator's signature.
"""
import collections, datetime as dt, json, os, re, sys
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import journal  # noqa: E402

DASHBOARD = "https://lennox9994.github.io/trading-bot-/"


def dashboard():
    try:
        html = requests.get(DASHBOARD, timeout=30).text
        return json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))
    except Exception as e:                                   # the brief must still be written
        return {"error": f"dashboard not readable: {e}"}


def newest_close_age():
    try:
        from gates import ohlc
        last = ohlc("QQQ").index[-1].date()
        return str(last), (dt.date.today() - last).days
    except Exception as e:
        return f"error: {e}", None


def main():
    now = dt.datetime.now(dt.timezone.utc)
    recs = journal.records()
    ts = lambda r: dt.datetime.strptime(r["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    day = [r for r in recs if now - ts(r) <= dt.timedelta(hours=24)]
    week = [r for r in recs if now - ts(r) <= dt.timedelta(days=7)]
    fails = collections.Counter(r["failed_gate"] for r in week if r["failed_gate"])
    top = fails.most_common(1)
    d = dashboard()
    last_bar, age = newest_close_age()
    reg = journal.registry()
    lim_kill = os.path.join(journal.ROOT, "KILL")
    brief = {
        "date": now.strftime("%Y-%m-%d"),
        "ideas_tested": len(day),
        "approved": sum(r["verdict"] == "APPROVE" for r in day),
        "tested_today": [f"{r['id']} {r['verdict']}" + (f" ({r['failed_gate']})" if r["failed_gate"] else "")
                         for r in day],
        "top_reject_7d": f"{top[0][0]} ({top[0][1]})" if top else None,
        "n_trials_to_date": journal.n_trials_to_date(),
        "live": ({"error": d["error"]} if "error" in d else {
            "dashboard_generated": d.get("generated"),
            "total_value": d["total"]["value"], "total_pnl": d["total"]["pnl"],
            "today_pnl": d["total"]["today_pnl"],
            "bots": {b["key"]: {"value": b["value"], "pnl": b["pnl"], "kill_line": b["kill"]["state"],
                                "positions": len(b["positions"])} for b in d["bots"]},
            "goal_per_month": d.get("goal")}),
        "data_last_bar": last_bar, "data_age_days": age,
        "kill_switch": os.path.exists(lim_kill),
        "registry": [f"{e['id']} at {e['stage']}" for e in reg],
        "awaiting_signature": [f"{e['id']}: {e['awaiting']}" for e in reg if e.get("awaiting")],
    }
    os.makedirs(os.path.join(journal.JOURNAL, "briefs"), exist_ok=True)
    path = os.path.join(journal.JOURNAL, "briefs", f"{brief['date']}.json")
    with open(path, "w") as f:
        json.dump(brief, f, indent=1)
        f.write("\n")
    print(json.dumps(brief, indent=1))
    print(f"\nwritten: {os.path.relpath(path, journal.ROOT)}")


if __name__ == "__main__":
    main()
