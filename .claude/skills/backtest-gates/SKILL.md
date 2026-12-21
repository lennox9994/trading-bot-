---
name: backtest-gates
description: Runs the seven validation gates on a strategy before it may trade. Use before any new strategy or rule change goes live, and when re-checking a live bot.
---

1. Run the strategy only through `python research/validate.py strategies/H-xxxx.py`
   (shared backtester `research/backtest.py` + `research/gates.py`). Do not write a
   separate backtester for it.
2. N is the journal's count, `research/journal.py:n_trials_to_date()`: 808 variants
   before the journal (2026-12-21) plus every journal record. Never reset it; every
   variant counts, passed or failed.
3. A strategy is approved only if all seven gates pass at the honest N:
   next-open fill profitable; 100+ trades; profitable at 2x costs; Sharpe >= 0.5 on
   the last 30%; profitable in 5 of 6 walk-forward windows; t > 3.0; deflated
   Sharpe >= 0.95.
4. Then the hard test on real bid/ask (`research/dip_hard.py` pattern, Research
   workflow) before anything goes live.
5. validate.py writes `journal/<id>.json` with each gate, its value and PASS/FAIL,
   and adds the strategy to `registry/approved.json` only if all seven pass.
   Summarise notable verdicts in `docs/WISSEN.md`.
