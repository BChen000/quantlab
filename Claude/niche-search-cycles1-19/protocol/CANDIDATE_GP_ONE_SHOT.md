# Locked, NOT RUN: one test of gross profit in small stocks on 2023-2026
Written 2026-12-28. It replaces CANDIDATE_S47_ONE_SHOT.md as the proposed use of the holdout, because the holdout can be used once and this candidate is stronger. The older plan is kept but would not also be run. The 2023-2026 holdout stays closed until the owner and his co-owner both say yes in plain words.
- Rule exactly as in code/c16_signals.py (signal 4) and code/c13_engine.py: gross profit by assets from the latest 10-Q or 10-K, stocks trading $0.2M to $20M a day at $2+, ranked every 21 trading days, top fifth bought, sold when out of the top 40%, same controls and costs.
- First figure: top fifth minus bottom fifth, before costs, one-sided p < 0.05 (Newey-West, 10 lags).
- Second figure, which decides whether it is worth trading by buying only: top fifth after costs, above zero.
- Chance the first figure passes over 4 years: about 92% if the effect is as strong as in 2012-2022 (10% a year), about 46% if half as strong.
- Expect it to be weaker: it was picked as the best of 12, and it did not repeat in stocks trading over $20M a day.
- Nothing about this rule after 2022 has been seen. Claude has general knowledge of those years and the exposures in HOLDOUT_EXPOSURE.md.
