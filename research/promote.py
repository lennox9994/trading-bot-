"""The promotion ladder (paper, Fig. 4): backtest -> paper -> pilot -> scale.

Only the operator (the account owner) promotes. Claude runs this only when the
operator has said so in their own words, naming the strategy and the stage.

    python research/promote.py H-0007 paper --by "operator, 2027-01-04"
    python research/promote.py H-0007 demote --why "live Sharpe below half of the test"

Exit rules written before each stage (demote at once, no debate):
  paper  60 trading days simulated on the live account's data
  pilot  1-2% of capital, real costs measured
  scale  up to its target; live Sharpe >= half the tested Sharpe
  any stage: a drawdown twice the backtest's expected drawdown sends it back down.
"""
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import journal  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("id")
ap.add_argument("stage", choices=journal.STAGES[1:] + ["demote"])
ap.add_argument("--by", default="")
ap.add_argument("--why", default="")
a = ap.parse_args()

reg = journal.registry()
entry = next((e for e in reg if e["id"] == a.id), None)
if entry is None:
    raise SystemExit(f"{a.id} is not in registry/approved.json: only strategies that passed all seven gates can climb.")
cur = journal.STAGES.index(entry["stage"])
if a.stage == "demote":
    if not a.why:
        raise SystemExit("give --why")
    entry["stage"] = journal.STAGES[max(0, cur - 1)]
    entry.setdefault("history", []).append({"ts": journal.now(), "to": entry["stage"], "why": a.why})
else:
    if not a.by:
        raise SystemExit("give --by: the operator's signature (who and when)")
    if journal.STAGES.index(a.stage) != cur + 1:
        raise SystemExit(f"{a.id} is at '{entry['stage']}': it can only move one stage up")
    entry["stage"] = a.stage
    entry.setdefault("history", []).append({"ts": journal.now(), "to": a.stage, "by": a.by})
entry["awaiting"] = None
journal.save_registry(reg)
print(f"{a.id} is now at stage '{entry['stage']}'")
