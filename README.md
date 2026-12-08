# Paper Trading Bots: two dip-buying bots, $100,000

Two bots on an Alpaca **paper** account (fake money), $50,000 each. Both buy
after a drop and sell at the first close above the buy price. They check and
trade once a day at 15:50 New York time, long only.

## The two bots
**Dip Nasdaq/S&P (2x): QQQ + SPY.** Buy when a symbol closed lower 3 days in
a row. Sell at the first close above the buy price, at -5% (stop), or after
20 trading days. Each symbol gets 1x the bot's money, so up to 2x in total.

**Dip 3x-ETFs (1x): TQQQ, UPRO, SOXL, TECL.** Buy when RSI(2) is below 20.
Same exit, stop -10%. Each symbol gets 1/4 of the bot's money, no borrowing.

## Honest expectations (hard backtest 2016-2026, $50k per bot)
Real Alpaca prices: decisions on the 15:49 price, fills at the real bid/ask
5 seconds after 15:50, whole shares, SEC/FINRA fees, 7%/yr margin interest
(`research/dip_hard.py`).

| Bot | per year | 2022-26 | worst drop | win rate | trades/yr | worst trade |
|---|---|---|---|---|---|---|
| Dip Nasdaq/S&P (2x) | +13.6% | +23.1% | -18.4% | 91% | 25 | -$17,367 |
| Dip 3x-ETFs (1x) | +25.4% | +19.7% | -36.6% | 83% | 94 | -$71,521 |
| Both together | +20.9% | +20.5% | -31.0% | | | |

At ~20%/yr, $100,000 makes about **$1,700/month**, a third of the $5,000 goal.
Wins are small and frequent, losses are rare but about 4x bigger than a win.
The 3x bot lost money in 2018, 2022 and 2026 so far. Backtests are not promises.

## Safety features
- **Kill line:** a bot that falls 40% (Nasdaq/S&P) / 60% (3x-ETFs) below its own
  peak sells everything and stops. To switch it back on, set the repo variable
  `BOT_RESUME_DIP_IDX` or `BOT_RESUME_DIP_3X` = the date to restart from.
- GitHub starts the afternoon job several times (it is often late). The first copy
  waits until 15:50 and trades; later copies see today's trades and do nothing.
- Positions the bots didn't buy themselves (older bots) are sold, not adopted.
- **Telegram (optional):** a message after every run, an alert if a run
  fails, and a weekly report on Fridays.
- `bot/alpaca.py` is hard-wired to Alpaca's **paper** endpoint.

## Setup (about 15 minutes, once)

1. **Alpaca paper account:** sign up free at alpaca.markets → switch to
   *Paper Trading* → *API Keys* → *Generate*. Copy the Key ID and Secret.
   (Paper accounts start with $100k fake money; the two bots use all of it.)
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

From then on it trades by itself every weekday at 15:50 New York time.
6. **Dashboard website:** *Settings → General → Danger Zone → Change
   visibility → Public* (free GitHub plans only publish public repos; the
   repo holds no keys), then *Settings → Pages → Source: **GitHub Actions***.
   The dashboard is then at `https://<your-user>.github.io/<repo-name>/` and
   refreshes after every trading run and every evening after the close.

### Run it on your own computer instead
```bash
pip install -r requirements.txt
export ALPACA_KEY_ID=...  ALPACA_SECRET_KEY=...  BOT_START_DATE=2026-12-09
python bot/run.py afternoon --dry-run   # what the bots would do now (no orders)
python bot/run.py afternoon             # start between 11:00 and 15:47 NY: waits for 15:50, trades
python bot/report.py            # profit vs. the $5k/month goal
python bot/dashboard.py         # writes site/index.html
```

## Files
- `bot/strategies.py`: the rules of both bots (shared by the live code and the backtests).
- `bot/run.py`: the daily live run (`afternoon`). `bot/report.py`: text report.
  `bot/dashboard.py` + `bot/dashboard_template.html`: the dashboard website.
- `bot/sleeves.py`, `bot/history.py`: work out each bot's money, open trades and daily
  value from Alpaca's own fill history, so the bots keep no files and can run anywhere.
- `bot/notify.py`: Telegram.
- `research/dip_hard.py`: hard backtest of both bots on Alpaca data (run it via the
  *Research* workflow). Older research: `backtest.py`, `research/orb.py`, `research/hard_test.py`.
- `tests/test_bot.py`: offline end-to-end test against a simulated account
  (also builds a sample dashboard).
- `.claude/skills/`: two Claude skills for testing strategies (MIT licence).
- `docs/WISSEN.md`: research notes (German).

## Rules worth knowing
- Don't trade QQQ, SPY, TQQQ, UPRO, SOXL or TECL by hand in the same paper account; that would mix up the books.
- Give it **at least 3–6 months** before judging. A single month says almost nothing.
