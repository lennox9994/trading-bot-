# Paper Trading Bots: day trading + swing, $50,000, long and short

Two automated bots on an Alpaca **paper** account (fake money), $25,000 each.
Goal set by the owner: $5,000/month on $50,000. The evidence below says that
is far out of reach; this is an experiment to measure the real costs.

## The two bots
**Day trading (ORB, QQQ)** — Zarattini, Barbon & Aziz (2024), *Can Day Trading
Really Be Profitable?* If the first 5-minute bar (9:30–9:35 New York) is green,
buy QQQ at 9:35; if red, sell it short. Stop at the other end of that bar,
target 10x the risk, otherwise closed at 15:50. Nothing is held overnight.

**Swing (RSI(2), SPY / IWM / DIA)** — Connors. Above the 200-day average and
RSI(2) below 10: buy. Below it and RSI(2) above 90: sell short. Out when the
price crosses the 5-day average, at the stop (3x the normal daily move) or
after 20 days. Checked every day at 15:50.

**Size:** every trade risks 2% of that bot's money (the loss if the stop is
hit); the position is capped at 4x the bot's money (broker margin).

## Honest expectations (backtests, $25k per bot)
| | per year | worst drop | avg per month |
|---|---|---|---|
| Day trading, cost 0 | 24% | -39% | ~$1,870 |
| Day trading, cost 0.005% per side | 13% | -44% | ~$520 |
| Day trading, cost 0.01% per side | 2% | -61% | ~$50 |
| Day trading, cost 0.02% per side | -16% | -89% | loses |
| Swing, cost 0.02% per side (2011–2026) | 7% | -50% | ~$270 |

The day-trading result depends almost entirely on trading costs (spread and
slippage of the stop orders); the paper account will show what they really
are. Even at zero cost, 2026 was -20%. The $5k/month goal would need ~10% per
month; neither bot comes close on average.

## Safety features
- **Kill line:** a bot that falls 50% (day trading) / 60% (swing) below its own
  peak closes its trades and stops. To switch it back on, set the repo variable
  `BOT_RESUME_ORB` or `BOT_RESUME_SWING` = the date to restart from.
- If GitHub starts the morning job too late (after 9:50), there is no day trade
  that day. A day trade left open by a failed run is closed the next morning.
- **Telegram (optional):** a message after every run, an alert if a run
  fails, and a weekly report on Fridays.
- `bot/alpaca.py` is hard-wired to Alpaca's **paper** endpoint.

## Setup (about 15 minutes, once)

1. **Alpaca paper account:** sign up free at alpaca.markets → switch to
   *Paper Trading* → *API Keys* → *Generate*. Copy the Key ID and Secret.
   (Paper accounts start with $100k fake money; the bot only uses $50k.)
2. **GitHub:** create a *private* repository and upload this folder.
3. In the repo: *Settings → Secrets and variables → Actions*:
   - *Secrets* tab: add `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY`.
4. *Actions* tab → *Paper trading bot* → *Run workflow* → mode `dry-run`
   to check it works without trading.
5. *Optional, Telegram on your phone:* in Telegram open **@BotFather** → `/newbot`
   → copy the token. Send your new bot any message, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and copy the
   number after `"chat":{"id":`. Add both as secrets `TELEGRAM_BOT_TOKEN`
   and `TELEGRAM_CHAT_ID`.

From then on it trades by itself every weekday (9:35 and 15:50 New York time).
6. **Dashboard website:** *Settings → General → Danger Zone → Change
   visibility → Public* (free GitHub plans only publish public repos; the
   repo holds no keys), then *Settings → Pages → Source: **GitHub Actions***.
   The dashboard is then at `https://<your-user>.github.io/<repo-name>/` and
   refreshes after every trading run and every evening after the close.

### Run it on your own computer instead
```bash
pip install -r requirements.txt
export ALPACA_KEY_ID=...  ALPACA_SECRET_KEY=...  BOT_START_DATE=2026-12-08
python bot/run.py orb-open --dry-run    # what the day trade would be
python bot/run.py afternoon --dry-run   # what the swing bot would do
python bot/run.py orb-open              # start ~9:05 NY: waits for 9:35, places the day trade
python bot/run.py afternoon             # start ~15:20 NY: closes the day trade, runs swing
python bot/report.py            # profit vs. the $5k/month goal
python bot/dashboard.py         # writes site/index.html
```

## Files
- `bot/strategies.py`: the rules of both bots (shared by the live code and the backtests).
- `bot/run.py`: live runs (`orb-open`, `afternoon`). `bot/report.py`: text report.
  `bot/dashboard.py` + `bot/dashboard_template.html`: the dashboard website.
- `bot/sleeves.py`, `bot/history.py`: work out each bot's money, open trades and daily
  value from Alpaca's own fill history, so the bots keep no files and can run anywhere.
- `bot/notify.py`: Telegram.
- `backtest.py`: swing backtest (Yahoo daily data). `research/orb.py`: day-trading
  backtest on Alpaca 5-minute data (run it via the *Research* workflow).
- `tests/test_bot.py`: offline end-to-end test against a simulated account
  (also builds a sample dashboard).
- `.claude/skills/`: two Claude skills for testing strategies (MIT licence).
- `docs/WISSEN.md`: research notes (German).

## Rules worth knowing
- Don't trade QQQ, SPY, IWM or DIA by hand in the same paper account; that would mix up the books.
- Give it **at least 3–6 months** before judging. A single month says almost nothing.
