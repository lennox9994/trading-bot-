"""The Validator's tool: run the seven gates on one strategy file and record the verdict.

    python research/validate.py strategies/H-0001.py

- N for gate 7 is the journal's trial count, this strategy included.
- Writes journal/<id>.json with every gate, its value and PASS/FAIL.
- Only if all seven pass: adds the strategy to registry/approved.json at stage
  "backtest". Moving it up the ladder (paper, pilot, scale) is the operator's call.
- A strategy id is tested once. A changed rule is a new hypothesis with a new id.
"""
import argparse, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import journal                                                    # noqa: E402
from backtest import load_strategy, runner, data_hash, BASE_COST  # noqa: E402
from gates import run_gates, cagr, sharpe                         # noqa: E402


def validate(path, sr_var=journal.SR_VAR, write=True):
    mod = load_strategy(path)
    if os.path.exists(os.path.join(journal.JOURNAL, f"{mod.ID}.json")):
        raise SystemExit(f"{mod.ID} is already in the journal: no idea is tested twice.")
    n = journal.n_trials_to_date() + 1
    run = runner(mod)
    note = getattr(mod, "OPEN_NOTE", None)
    eq, rows = run_gates(f"{mod.ID} {mod.HYPOTHESIS[:60]}", run, (n,), sr_var, open_note=note)
    _, tr = run("close", BASE_COST)
    r = eq.pct_change().dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    gates_out = [{"gate": g, "value": v, "pass": bool(ok)} for g, v, ok in rows]
    failed = next((g["gate"] for g in gates_out if not g["pass"]), None)
    dh, last_bar = data_hash(mod.SYMBOLS)
    rec = {
        "id": mod.ID, "author": mod.AUTHOR, "family": mod.FAMILY,
        "hypothesis": mod.HYPOTHESIS, "reason": mod.REASON, "failure_mode": mod.FAILURE,
        "inputs": {"symbols": list(mod.SYMBOLS), "data": "Yahoo daily, adjusted",
                   "period": [str(eq.index[0].date()), str(eq.index[-1].date())],
                   "last_bar": last_bar, "data_sha": dh, "code_sha256": mod.CODE_SHA256,
                   "file": os.path.relpath(path, journal.ROOT)},
        "stats": {"cagr": round(cagr(eq), 4), "sharpe": round(sharpe(r), 3),
                  "t": round(sharpe(r) * math.sqrt(years), 2),
                  "max_drawdown": round(float((eq / eq.cummax() - 1).min()), 4),
                  "trades": int(len(tr)), "win_rate": round(float((tr.pnl > 0).mean()), 3) if len(tr) else 0.0,
                  "usd_per_month_on_50k": round(50_000 * ((1 + cagr(eq)) ** (1 / 12) - 1))},
        "gates": gates_out,
        "verdict": "APPROVE" if failed is None else "REJECT",
        "failed_gate": failed,
        "n_trials_to_date": n,
        "sr_var": sr_var,
        "ts": journal.now(),
    }
    print(f"\n    VERDICT {rec['verdict']}" + (f" (first failed gate: {failed})" if failed else ""))
    if write:
        print(f"    journal: {journal.write(rec)}")
        if failed is None:
            reg = journal.registry()
            reg.append({"id": mod.ID, "stage": "backtest", "approved_ts": rec["ts"],
                        "code_sha256": mod.CODE_SHA256, "file": rec["inputs"]["file"],
                        "awaiting": "operator signature for stage 'paper'"})
            journal.save_registry(reg)
            print("    registry: added at stage 'backtest' (awaiting the operator's signature for 'paper')")
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--sr-var", type=float, default=journal.SR_VAR)
    ap.add_argument("--dry", action="store_true", help="print only, write nothing (does not count as a trial)")
    a = ap.parse_args()
    for f in a.files:
        validate(f, a.sr_var, write=not a.dry)
