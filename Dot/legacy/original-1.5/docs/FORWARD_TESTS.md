# Forward tests

A forward test is registered before its data exists. It is the only kind that can earn evidence grade A.

## First, freeze a test plan

Any confirmatory experiment, including a forward test, needs the idea to be in a frozen test plan.

```
quantlab plan draft
quantlab plan freeze
```

The draft lists every idea by its permanent ID, marks blocked ones as skipped and duplicates as duplicates, and shows which ideas overlap. Edit `experiments/test_plan.json` before you freeze it: choose what to test, and give a reason for every skip. A frozen plan cannot be changed. When new ideas arrive, freeze a new plan. The old one stays in the history. Skipped ideas still count in the correction.

## Start one

```
quantlab forward experiments/sp500_ma12_spy_latest.json --months 60
```

This freezes the rule, costs, benchmarks, test, start date and end date. The first decision is made at the next month end. 36 months is the minimum.

Read the line about what the test can detect. For the 12-month rule on SPY, 60 months can only detect a Sharpe difference of about 1.2, which is far larger than any plausible effect. A forward test makes sense for ideas that place many independent bets. For slow monthly rules it mostly keeps an honest record.

## While it runs

Keep the dashboard open, or run `quantlab sync`, on the evening of each month's last trading day. Any time from 6 pm New York time until the next market open is on time.

Each month QuantLab downloads fresh prices, works out the decision and stores it with the data hash, the time and the deadline. A stored decision cannot be changed. No order is placed.

Performance is hidden until the end date, so nobody can stop early on a lucky stretch.

## At the end

`quantlab run` refuses until the end date has passed and both prices and Treasury bill returns have been published. It then freezes the final data and runs the test once. Running it again gives the same numbers from the same data.

The grade depends on whether the plan was kept:

| Grade | When |
|---|---|
| A | Same rule, no revised decisions, at least 90% recorded before the trade |
| B | Same rule, but more than 10% recorded late or never |
| C | A later data revision changed a recorded decision |
| D | The code no longer makes the decisions it made at registration |

## Rules the program enforces

- A window in the future must be confirmatory, have an end date, and use a source that keeps updating.
- A confirmatory experiment tests one rule. It cannot contain a parameter search or a walk-forward.
- It must be executable. An index or a trade at the signal price cannot confirm anything.
