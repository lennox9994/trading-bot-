---
name: backtest-gates
description: Runs the seven validation gates on a strategy before it may trade. Use before any new strategy or rule change goes live, and when re-checking a live bot.
---

1. Run the strategy only through `research/gates.py` (`simulate` + `gates`). Do not
   write a separate backtester for it.
2. Count every strategy variant tried so far in this project (N). Do not reset it:
   `results/grid.csv`-style grids count row by row. As of 2026-12-21, N is about 808 (800 + four in research/candidates.py + four in research/replacements.py).
3. A strategy is approved only if all seven gates pass at the honest N:
   next-open fill profitable; 100+ trades; profitable at 2x costs; Sharpe >= 0.5 on
   the last 30%; profitable in 5 of 6 walk-forward windows; t > 3.0; deflated
   Sharpe >= 0.95.
4. Then the hard test on real bid/ask (`research/dip_hard.py` pattern, Research
   workflow) before anything goes live.
5. Record the verdict, pass or fail, with the gate values in `docs/WISSEN.md`.
