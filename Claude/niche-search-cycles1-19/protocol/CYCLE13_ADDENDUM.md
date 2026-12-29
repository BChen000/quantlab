# Cycle 13 details fixed before any real signal was scored (2026-12-28)
- "At least 3 signals" counts signals 1 to 8 and 11. Signals 9 and 10 are zero for most stocks and do not count.
- The p used is the larger of two: from the spread of the 300 fake signals, and from the daily series itself (Newey-West, 10 lags). Real signals can share hidden risks that fake ones do not, so the fake-signal noise alone would flatter them.
- The gate uses the larger noise too. The real score's noise is computed for this without printing its average.
- Strict bar for the gate: z = 3.13 (0.05 divided by 58).
- Industry: 2-digit SIC with at least 15 eligible stocks, else one shared group. Controls are ranks, refreshed every 5 days.
- A held stock that stops trading goes to cash until the next ranking. If its last price is under $1, a further 30% is lost.
