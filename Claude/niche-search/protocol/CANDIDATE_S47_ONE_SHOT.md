# Locked, NOT RUN: one test of the combined score on 2023-2026
Written 2026-12-28. The 2023-2026 holdout stays closed. This runs only if the owner and his co-owner both say yes in plain words. It can be used once.
- Score, ranking, stocks ($0.2M to $20M a day), monthly dates and costs exactly as in CYCLE13_FROZEN.md and code/c13_signals.py, c13_engine.py. No changes after seeing any result.
- Main figure: best fifth minus worst fifth, extra return over similar stocks, before costs. One-sided p < 0.05 from the daily series (Newey-West, 10 lags). It is the main figure because it has the least noise.
- Second figure, which decides whether it is worth trading by buying only: best fifth after costs above zero.
- Chance of passing over 4 years: about 81% if the effect is as strong as in 2012-2022 (6.8% a year), about 35% if it is half as strong. A fail therefore would not fully rule it out.
- Weak point: Claude has general knowledge of these years and has seen the items listed in HOLDOUT_EXPOSURE.md. No return of this score after 2022 has been seen.
