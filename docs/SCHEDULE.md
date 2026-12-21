# Scheduled tasks of the research plane (paper, Section VI-B, Listing 10)

They run as Claude Code cloud scheduled tasks (claude.ai, Anthropic's cloud), each in a fresh
session with this repository, so they work while every laptop is closed. The live bot does not
depend on them: it runs on GitHub Actions (`.github/workflows/trade.yml`).
They only start once the operator has said which ones to switch on.

Every session first runs `scripts/setup_research.sh`. The Tauric key reaches it as a network
secret for api.tauric.ai (never in this repository); with a dummy `TAURIC_API_KEY=x` the proxy
puts in the real key.

| UTC (New York) | Days | Seat | Job |
|---|---|---|---|
| 00:30 (19:30) | Tue-Sat | orchestrator | research night: ideas -> strategies -> gates -> brief, commit + push |
| 21:45 (16:45) | Mon-Fri | ops-monitor, risk-officer | after-close health and limit check, journal/ops/ |
| 04:30 Sun (23:30 Sat) | Sun | validator | weekly re-test of registry entries |

## Prompts

Research night:
> Run `bash scripts/setup_research.sh`. Then act as the orchestrator in .claude/agents/orchestrator.md:
> run one research night (alpha-researcher, quant-developer, validator), write the morning brief
> with `python research/brief.py`, commit journal/, strategies/ and registry/, and push to main.
> Follow CLAUDE.md's hard rules. End with the brief in five lines: ideas tested, approved,
> top reject, live P&L, anything waiting for the operator.

After-close check:
> Act as the ops-monitor (.claude/agents/ops-monitor.md), then as the risk-officer
> (.claude/agents/risk-officer.md). Commit journal/ops/ and push. Report only failures and
> limits within 20% of firing; otherwise one line "all checks ok".

Weekly re-test:
> Act as the validator (.claude/agents/validator.md), weekly re-test section. Commit and push.
