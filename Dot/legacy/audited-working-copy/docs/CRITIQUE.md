# What was wrong or missing in the plan

The plan was good. These points change how it had to be built.

## 1. Ideas from social media have already seen the data

A trading idea goes viral because it worked on past prices. Testing it on the same past prices tells you little. An untouched holdout does not fix this, because the person who made the video had already seen it.

McLean and Pontiff (Journal of Finance, 2016) measured this for 97 published stock predictors: returns were 26% lower outside the original sample and 58% lower after publication.

**What was built:** every experiment gets an evidence grade from the program, not from the researcher.

| Grade | Meaning |
|---|---|
| A | The test period starts after registration |
| B | Fixed rule, period after the idea became public, not opened here before |
| C | Fixed rule on history that was already known |
| D | Parameters were picked by searching the same data, or survivorship bias was accepted |

Only A and B can be registered as confirmatory. The first experiment is a C.

## 2. Keeping failed experiments does not stop selection bias

With 38 independent ideas that all do nothing, testing each at 5% gives about 1.9 false discoveries on average, and an 86% chance of at least one. Saving the failures only helps if they are counted.

**What was built:** `quantlab multiplicity` counts every idea Dot has collected, including ones it never sent and ones QuantLab could not read. Untested ideas enter with p = 1, so testing the promising ones first gives no advantage. The database refuses edits and deletions, and its event log is a hash chain.

## 3. Ordinary permutation tests are wrong here

Shuffling daily returns destroys volatility clustering, which moving-average rules feed on. Simulations here showed the damage: on 1,191 months of fake data with no trends, a shuffle test raised a false alarm 9.9% of the time instead of 5%.

**What was built:** the timing test shifts the whole signal along the calendar, and the main simulation flips the sign of each month's surprise while keeping its size, so volatility stays exactly as it was. The shuffle test is still reported, with a warning.

## 4. The volatility-matched benchmark repeats the Sharpe ratio

A fixed mix of stocks and cash has almost the same Sharpe ratio as stocks alone. So beating a volatility-matched mix and having a higher Sharpe ratio are the same claim. It is reported because it puts the difference in percent a year, not because it is a second piece of evidence.

Both matched benchmarks use the strategy's own full-period averages, which nobody could know in advance. They are yardsticks.

## 5. The deflated Sharpe ratio is easy to misuse

Any strategy that holds stocks most of the time has a positive Sharpe ratio, because stocks have gone up. Deflating that number tests nothing about timing.

**What was built:** it is applied to the strategy's return minus a fixed mix with the same average exposure.

## 6. Free data cannot remove survivorship bias for single stocks

Yahoo lists companies that still exist. Any stock-picking idea tested on today's S&P 500 members will look good.

**What was built:** ideas that use a list of today's stocks are blocked. They can only run with `accept_survivorship_bias`, which fixes the grade at D. Ideas on index funds are fine.

## 7. One timing rule cannot be proved on one market

This is the largest limit. With 22 years of SPY data, the main test can only detect a Sharpe difference of about 0.56. Detecting 0.20 would take roughly 177 years. "Inconclusive" is the expected answer for most monthly timing rules, even good ones.

Rules that make many independent bets (many markets, or many trades) can be tested much better. Rank Dot's ideas with that in mind.

## 8. Dot's text is untrusted

Web pages can contain instructions aimed at AI agents, and Dot copies text from web pages.

**What was built:** idea files have a strict format with no place for code. Nothing in them is ever executed. Text that looks like commands or instructions to an AI is blocked until a person reads it.

## 9. Independent verification needs independent code

Codex re-running the same program would repeat the same bugs.

**What was built:** two separate engines must agree on every run, and `tools/independent_check.py` recalculates the headline numbers from the raw download without using QuantLab, NumPy or pandas.

## 10. A long history is not a strategy

The 1927 to 2026 test uses a whole-market index that nobody could buy, at the same price that gives the signal. It is useful background and nothing more.

**What was built:** the program labels every experiment executable or reference from its data and its fill rule. Reference runs are shown separately, never enter the correction, and cannot be confirmatory.

## Left out on purpose

- **Multi-stock ranking strategies.** Both engines accept several assets, but the experiment runner handles one risky asset plus cash. It should grow when a testable idea needs it.
- **Short selling, leverage and options.** Realistic borrow costs are not free.
- **Taxes.** They depend on you. They would hurt a timing rule more than buy and hold.
- **Intraday tests.** Long free intraday history does not exist for US stocks and funds.
