# Cycle 14 frozen protocol, 2026-12-28, written after test 47 was scored and before anything below was run
Known: test 47 (combined score, stocks trading $0.2M to $20M a day) made +3.45% a year before costs and +2.45% after, p = 0.0049, against similar stocks. Not enough for the strict bar over 58 tests.
Question: does the same score pick better stocks among stocks it has never been run on? Same years, different companies. Nothing in the score, the ranking or the trading rule changes.
- Test 59: stocks trading over $20M a day.
- Test 60: stocks trading $50,000 to $200,000 a day.
Both need price $2+ and 127 days of history. Main figure: before costs, because the question is whether the ranking works. After-cost results are shown and decide whether it could be traded.
p as in cycle 13 (larger of 200 fake signals and the daily series). Each needs p < 0.05 on its own as a confirmation; the Holm figure over 60 is also shown.
Expected before running: weaker in the heavily traded group, stronger before costs in the thin group, where costs may eat it.
Also shown for test 47, not used to pass: trimming the best and worst 1% of stock-months together. Trimming only the best 1% removes far more than any real edge from a broad portfolio, so that cycle 13 condition could not have been met; fake signals are run through it to show this.
