# Trading bot: notes for Claude

## Goal
- $5,000/month on $100,000 (5%/month), paper trading, high risk is wanted.
  Always say plainly how far the evidence is from that goal; never promise it.
- Ask decisions as short A/B/C choices.

## What runs
- Alpaca **paper** account ($100k; the two bots manage all of it).
  `bot/alpaca.py` is hard-wired to the paper endpoint.
- GitHub Actions (`.github/workflows/trade.yml`), each job listed at two UTC
  times for summer/winter time: `run.py afternoon` (cron every 30 min 12:07-20:37 UTC because
  GitHub starts schedules hours late; `scripts/gate.py` waits, or if it is too early hands over
  to a fresh workflow_dispatch run, so one copy is waiting at 15:50; idempotent), report + dashboard 21:30 UTC, Telegram on Fridays.
  Secrets: ALPACA_KEY_ID, ALPACA_SECRET_KEY, optional TELEGRAM_*.
- Dashboard: GitHub Pages of this repository.
- Since 2026-12-09 two dip bots, $50k each (`bot/strategies.py`, DIP_BOTS), long only,
  one check at 15:50 NY: dip_idx = QQQ+SPY, buy at RSI(2)<20 (was 3 down closes until 2026-12-21), 2x (1x per symbol),
  stop -5%; dip_3x = TQQQ/UPRO/SOXL/TECL, buy at RSI(2)<20, 1x, stop -10%. Both sell at
  the first close above the buy price or after 20 days. Kill lines -40% / -60%.
  ORB day trading and RSI(2) swing are retired; leftover SGOV/IWM/DIA and positions
  the bots didn't buy are sold by the afternoon run.
- The bots keep no state files: money and open trades are rebuilt from Alpaca
  fills (`bot/sleeves.py`, `bot/history.py`). Don't trade QQQ/SPY/TQQQ/UPRO/SOXL/TECL by hand.

## Memebot (since 2026-12-28, separate from the Alpaca bots)
- `memebot/`: Solana memecoin **paper** bot, no wallet, no keys, no order code. Three copied strategies, each
  paired with a random-coin twin, plus own large-coin rules that failed their sealed test (`memebot/research/ERGEBNIS.md`).
- `memebot.yml` runs 5.5 h, pushes its state to branch `memebot-daten` (status page = its README), then starts the
  next run; `memebot-waechter.yml` restarts it if none is active. Only the bot writes to `memebot-daten`.
- Pass mark, fixed before the first trade (`URTEIL` in `memebot/bot/config.py`, `memebot/bot/auswertung.py`): 200 trades and 30 days,
  95% range above 0, secured lead over the twin, still positive without the 3 best trades. Do not move it.
- Test: `python -m pytest -q memebot/tests` (needs `memebot/requirements.txt` and pytest).

## Evidence so far (backtests, costs included)
- dip_idx switched to RSI(2)<20, decided 2026-12-21 (gates: +16%/yr, 6 of 7 gates,
  `research/replacements.py`); not yet in the Alpaca hard test.
- Dip bots, hard test 2016-2026 (`research/dip_hard.py`, real bid/ask at 15:50, fees,
  margin interest): dip_idx +13.6%/yr (2022-26 +23%), worst drop -18%, win 91%;
  dip_3x +25.4%/yr (2022-26 +20%), worst drop -37%, win 83%, worst trade -$71k;
  together +20.9%/yr, drop -31%, ~$1,700/month on $100k (a third of the goal).
- ORB (retired), 2016-2026, 2% risk up to 4x: 24%/yr at zero cost, 13% at 0.005% cost
  per side, 2% at 0.01%, loses at 0.02%. Extremely cost-sensitive; 2026 -20%
  even at zero cost. Measure real costs on paper before trusting it.
- Swing (retired), 2011-2026: ~7%/yr, worst drop -50%, ~$270/month on $25k.
- Old 3x trend bot: ~24%/yr, worst drop -42%. More leverage was worse.
- Tested and rejected: ETF momentum rotation, HAA, GEM, QQQ/gold 200-day rule,
  TQQQ buffer, 20-day breakout. Details: `docs/WISSEN.md`.

## The fund: research plane (built 2026-12-21, from the paper "How to Build a One-Person Hedge Fund on Claude")
- Mission: find strategies that pass every gate in `.claude/skills/backtest-gates`. Paper trading first.
- Seats in `.claude/agents/`: orchestrator, alpha-researcher, quant-developer, validator,
  risk-officer, ops-monitor. They hand over through files, never chat:
  `journal/ideas/<date>.md` -> `strategies/H-xxxx.py` (`research/check_strategy.py`)
  -> `research/validate.py` -> `journal/H-xxxx.json` (+ `registry/approved.json` only if all
  seven gates pass) -> `research/brief.py` -> `journal/briefs/<date>.json`.
- One shared backtester: `research/backtest.py` (+ `research/gates.py`). Cross-checked by
  NautilusTrader: `research/nautilus_check.py` gives the same result for dip_3x.
- N for gate 7 = `research/journal.py:n_trials_to_date()` (808 before the journal + every record).
- Hard rules:
  - Never place a live order or change `bot/` without the operator's approval.
  - Never edit `risk/` or any .env file (blocked by `.claude/hooks/guard.sh`); never delete `KILL`.
  - Never promote a strategy (`research/promote.py`) unless the operator says so, naming it and the stage.
  - Every claim cites a file in `journal/` or `docs/`, or a command's output.
  - Adjusted prices only; name a fixed universe incl. delisted names for stock universes.
  - Log every hypothesis, passed or failed; never test an id twice.
- Vocabulary: "approved" = passed all seven gates (Table IV) and is in `registry/approved.json`.
- Live safety (`bot/risk.py`, `risk/limits.toml`): every buy passes a pre-trade check; a file
  named `KILL` at the top of the repository makes the next run sell everything and stop.
- Tools in the cloud session (not in the repository): TradingAgents CLI (`tradingagents -p`,
  Tauric data; key via TAURIC_API_KEY or `tradingagents key tauric`), Hummingbot (crypto only,
  not connected to anything), NautilusTrader (pip, for `research/nautilus_check.py`).
  `scripts/setup_research.sh` installs TradingAgents and NautilusTrader.

## How to work here
- Before changing the strategy: backtest it (`research/dip_hard.py` via the Research workflow), split 2011-2018 vs 2019-2026, include costs, compare with the current bot.
  The `backtest-expert` skill has the checklist.
- Run `python tests/test_bot.py` and `python tests/test_research.py` and `python tests/test_gate.py` (offline) after any change.
- Check real runs with `gh run list` / `gh run view <id> --log`; don't trust a
  green tick alone.
- Record new findings in `docs/WISSEN.md` (German).
- This repository is public: never commit keys or personal details.
