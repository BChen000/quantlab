# Cycle 13 gate, second attempt (2026-12-28), before any real average was seen
First attempt: a 4% edge passes the strict bar 72% of the time, below the 80% gate. Kept in results/cycle13_gate_first.json.
Cause: fake signals were taken from any random stock, often one listed in different years, so fake portfolios held 184 stocks against 389 for the real score. Fewer stocks means more noise than the real test has.
Change: each stock now gets the signal history of a random stock from the 100 most similar in when they were eligible. Nothing about the real score, the portfolio rules or the bar changes. Seen so far for the real score: its noise, turnover, cost and number of stocks, not its return.
