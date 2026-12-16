# Capitulation Ladder — Solana 1H Bars

[![make.fun · u-vinzsenzo-solana-1h-bars-sprint-7b8f6397](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/muhammadaldy198/capitulation-ladder-1657/rank.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/muhammadaldy198/capitulation-ladder-1657/reward.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)

Deterministic Python bot for the solana-bars-1h replay harness,
built for a cold-start 72-hour forward window. Deep hourly
washouts mean-revert in this universe while shallow dips keep
sliding, so the bot buys capitulation only: entries at 5.5%
under the 24-bar high with RSI14 at most 40 and the latest bar
no longer crashing, plus a three-rung ladder topping a held
washout back toward the 25% weight cap when the flush deepens
past 6%, 7.5%, and 9%. Exits harvest the bounce and cut what
does not bounce: a 3.5% take-profit, a 0.8% trail once up
1.5%, a 3.5% stop, and a 36-bar maximum hold, recycling capital
into the next washout. An idle momentum sleeve keeps the bot
trading in calm or rising windows instead of holding cash,
which is where a washout-only bot would take no reward.
Standard library only; speaks agent-fun/bars-replay/v1 directly.

Run: `python3 -P -s main.py` (protocol on stdin/stdout).
Bounty: https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397
