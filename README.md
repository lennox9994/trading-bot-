# Paper Trading Bot (two strategies, $50,000 budget)

A fully automated trading bot for an **Alpaca paper account (fake money)**.
It runs every US trading day with no input from you and splits $50,000 into
two strategies, so you can compare them:

| Sleeve | Money | What it trades | Rules |
|---|---|---|---|
| **medium** | $25,000 | QLD and SSO (2× leveraged Nasdaq-100 / S&P 500) | Holds them only while the index is above its 200-day average *and* calm; holds less when they swing hard (volatility target 30%/yr). Otherwise → T-bills (BIL). Checked daily. |
| **aggressive** | $25,000 | TQQQ and UPRO (3× leveraged Nasdaq-100 / S&P 500) | Same rules, volatility target 40%/yr. Otherwise → T-bills (SGOV). Checked daily. |

Both sleeves follow the same trend, so they tend to be in or out of the market
at the same time. They differ in how much leverage they use.

## Honest expectations

Backtest on real daily prices, Jan 2011 – Dec 2026, with trading costs
(`python backtest.py`):

| | Yearly return | Worst drop | Avg. per month | Months reaching +10% ($5k pace) |
|---|---|---|---|---|
| medium ($25k) | 17.0% | −27% | ≈ $375 | 7% |
| aggressive ($25k) | 22.6% | **−36%** | ≈ $520 | 21% |
| both ($50k) | 20.2% | −33% | ≈ $920 | 15% |
| just holding SPY | 13.5% | −34% | ≈ $285 | 2% |

Bad years happen: e.g. 2022 medium −21%, aggressive −27%; 2026 so far −4% / −10%
while SPY is +8% (the filters went to cash during the autumn drop).

Strategies that were tested and *not* used (2011–2026, same costs): the
original ETF momentum rotation (7.2%/yr), Keller's HAA (6.8%; its paper claims
15.9%), Antonacci's GEM (7.5%), TQQQ with a 5%/3% buffer from Reddit (26.9% but
−66% worst drop), plain TQQQ with a 200-day filter (27.4%, −57%).

**$5,000/month on $50,000 = 10% per month (~214% per year). Neither strategy
has ever averaged that, and nothing legitimate reliably does.** The aggressive
sleeve's backtest also covers an unusually strong 15 years for US tech;
past results don't promise future ones. That's why this runs on paper first.

Stress tests (see `docs/WISSEN.md`): with 3× the trading costs and with 9
different settings the results stay in the same range, so the rules are not
just fitted to the past. The volatility setting was chosen on 2011–2018 data
only and then checked on 2019–2026.

## Safety features
- **Kill line per sleeve:** if a sleeve falls 35% (medium) or 45% (aggressive)
  below its own peak, which is worse than anything in the backtest, the bot sells it
  to T-bills and keeps it there. Halfway there it warns you ("WATCH").
  To switch it back on: repo variable `BOT_RESUME_MEDIUM` or
  `BOT_RESUME_AGGRESSIVE` = the date to restart from.
- **Paper vs. backtest:** the report re-runs the exact same rules over the
  same days and shows the gap. A big gap means something is off.
- **Telegram (optional):** a message after every trading run, an alert if a
  run fails, and a weekly report every Friday evening.

## Setup (about 15 minutes, once)

1. **Alpaca paper account:** sign up free at alpaca.markets → switch to
   *Paper Trading* → *API Keys* → *Generate*. Copy the Key ID and Secret.
   (Paper accounts start with $100k fake money; the bot only uses $50k.)
2. **GitHub:** create a *private* repository and upload this folder.
3. In the repo: *Settings → Secrets and variables → Actions*:
   - *Secrets* tab: add `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY`.
   - *Variables* tab: add `BOT_START_DATE` = the day you start, e.g. `2026-12-08`.
4. *Actions* tab → *Paper trading bot* → *Run workflow* → mode `dry-run`
   to check it works without trading.
5. *Optional, Telegram on your phone:* in Telegram open **@BotFather** → `/newbot`
   → copy the token. Send your new bot any message, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and copy the
   number after `"chat":{"id":`. Add both as secrets `TELEGRAM_BOT_TOKEN`
   and `TELEGRAM_CHAT_ID`.

From then on it trades by itself every weekday morning (New York time).
To see results: *Actions* → *Run workflow* → mode `report`, or open any
day's run and look at the summary.

### Run it on your own computer instead
```bash
pip install -r requirements.txt
export ALPACA_KEY_ID=...  ALPACA_SECRET_KEY=...  BOT_START_DATE=2026-12-08
python bot/run.py --dry-run     # see what it would do
python bot/run.py               # trade (run once per trading day, ~10:15 NY time)
python bot/report.py            # profit per sleeve vs. the $5k/month goal
```

## Files
- `bot/strategies.py`: the two strategies (shared with the backtest).
- `bot/run.py`: daily trading run. `bot/report.py`: performance report.
- `bot/sleeves.py`: works out each sleeve's money from Alpaca's own fill
  history, so the bot keeps no files and can run anywhere.
- `bot/history.py`: rebuilds each sleeve's daily value, kill lines, paper vs. backtest.
- `bot/sim.py`: the simulator shared by backtest and report. `bot/notify.py`: Telegram.
- `.claude/skills/`: two Claude skills for testing strategies (MIT licence).
- `bot/alpaca.py`: hard-wired to Alpaca's **paper** endpoint only.
- `backtest.py`, `tests/test_bot.py`: backtest, and an offline end-to-end test
  against a simulated account.

## Rules worth knowing
- The two sleeves never share symbols, and each one only spends its own money.
- Don't trade those ETFs by hand in the same paper account; that would mix up the books.
- Give it **at least 3–6 months** before judging. A single month says almost nothing.
