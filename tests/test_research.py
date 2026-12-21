"""Offline tests of the research plane: the shared backtester's fills and costs
(paper, Listing 5 instruction), the look-ahead check and the trial count.

    python tests/test_research.py
"""
import os, sys, json, subprocess, tempfile
import numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "research"))
import backtest, journal  # noqa: E402

idx = pd.bdate_range("2020-01-01", periods=300)
rng = np.random.default_rng(1)
C = pd.DataFrame({"A": 100 * np.cumprod(1 + rng.normal(0.0005, 0.01, len(idx)))}, index=idx)
O = C.shift(1).fillna(100.0).mul(1 + rng.normal(0, 0.003, len(idx)), axis=0)

# 1. hold 1x from the first close: equity follows the close-to-close price, minus one buy cost
w = pd.DataFrame({"A": 1.0}, index=idx)
eq, tr = backtest.segments(O, C, w, "close", 0.001, start=str(idx[1].date()))
expect = backtest.CAP * (1 - 0.001) * C["A"].iloc[-1] / C["A"].iloc[0]
assert abs(eq.iloc[-1] / expect - 1) < 1e-9, (eq.iloc[-1], expect)

# 2. next-open fill: bought at the second day's open instead of the first close
eq2, _ = backtest.segments(O, C, w, "next_open", 0.001, start=str(idx[1].date()))
expect2 = backtest.CAP * (1 - 0.001) * C["A"].iloc[-1] / O["A"].iloc[1]
assert abs(eq2.iloc[-1] / expect2 - 1) < 1e-9, (eq2.iloc[-1], expect2)

# 3. costs: alternating in/out every day loses exactly the cost per side on each change
flip = pd.DataFrame({"A": [1.0 if i % 2 == 0 else 0.0 for i in range(len(idx))]}, index=idx)
e0, t0 = backtest.segments(O, C, flip, "close", 0.0, start=str(idx[1].date()))
e1, _ = backtest.segments(O, C, flip, "close", 0.001, start=str(idx[1].date()))
changes = (flip["A"].diff().abs().iloc[1:-1] > 0).sum() + 0   # trades decided inside the window
assert e1.iloc[-1] < e0.iloc[-1], "costs did not reduce the result"
assert 0.9 < (e0.iloc[-1] / e1.iloc[-1]) / (1 / 0.999) ** changes < 1.1
assert len(t0) > 100, "round trips not counted"

# 4. leverage above 1 pays margin interest: flat prices, 2x for a year loses about 7%
Cf = pd.DataFrame({"A": 100.0}, index=idx); Of = Cf.copy()
e, _ = backtest.segments(Of, Cf, w * 2, "close", 0.0, start=str(idx[1].date()))
days = (idx[-1] - idx[1]).days
assert abs(e.iloc[-1] / backtest.CAP - (1 - 0.07 * days / 365)) < 0.01

# 5. the trial count includes the seed and every journal record
with open(journal.SEED) as f:
    seed = json.load(f)["n_trials_before_journal"]
assert journal.n_trials_to_date() == seed + len(journal.records())
assert journal.next_id() > max([r["id"] for r in journal.records()] + ["H-0000"])

# 6. the guard hook blocks edits of the limits and deleting KILL, and allows normal work
guard = os.path.join(ROOT, ".claude", "hooks", "guard.sh")
def blocked(tool_input):
    return subprocess.run([guard], input=json.dumps({"tool_input": tool_input}), text=True,
                          capture_output=True).returncode == 2
assert blocked({"file_path": "/repo/risk/limits.toml"})
assert blocked({"command": "sed -i s/0.75/9/ risk/limits.toml"})
assert blocked({"command": "rm KILL"})
assert not blocked({"command": "touch KILL"})
assert not blocked({"file_path": "/repo/strategies/H-0002.py"})
assert not blocked({"command": "python research/validate.py strategies/H-0002.py"})
print("OK: backtester fills, costs, margin, trial count and guard hook")
