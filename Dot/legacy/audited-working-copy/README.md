# QuantLab

A local lab for testing trading ideas. Dot sends ideas as JSON, QuantLab tests them on saved market data, and Codex checks the results. It never connects to a broker and never places a trade.

## Install on your Mac

1. Double-click the ZIP to unpack it.
2. Open Terminal and run:

   ```
   cd ~/Downloads/quantlab-1.5
   bash install.sh
   ```

   This version already contains Dot's 38 ideas, all earlier runs and Codex's four audits. Only if you added something yourself in an older folder, bring it along by naming that folder:

   ```
   bash install.sh --history-from ~/Downloads/quantlab-1.4
   ```

   If you also ran experiments in that folder, keep it and use this one beside it. The two histories cannot be merged.

3. Double-click `QuantLab.command` in the folder. The dashboard opens in your browser.

The installer needs Python 3.11 to 3.14. If you do not have it, it tells you where to get it. If you move the folder later, run `bash install.sh` again.

## Everyday use

Leave the dashboard open. It imports new files every few seconds and lists what needs you.

- **Dot's ideas:** paste [docs/DOT_INSTRUCTIONS.md](docs/DOT_INSTRUCTIONS.md) into Dot, then put its file in `inbox`.
- **Codex's reviews:** put its `.json` file or whole `.zip` in `reviews`.

Three rounds of tests are done: [docs/ROUND_1.md](docs/ROUND_1.md), [docs/ROUND_2.md](docs/ROUND_2.md) and [docs/ROUND_3.md](docs/ROUND_3.md). Before you test more ideas, run `quantlab plan draft`, edit the file it writes, and run `quantlab plan freeze`.

Bitcoin tests with the order engine download 150 MB of minute prices the first time and take one to seven minutes and 2 GB of memory each.

If some ideas do not match the format, the others are still accepted. A file in `outbox` tells Dot what to fix. Paste it into Dot.

## Commands

Run `source .venv/bin/activate` in the folder first.

| Command | What it does |
|---|---|
| `quantlab dashboard` | Opens the dashboard. `--save FILE` writes a copy you can keep |
| `quantlab sync` | Imports files and records forward decisions, once |
| `quantlab ideas` | Lists ideas. Add an ID to see one |
| `quantlab clear H-0007 "reason"` | Unblocks an idea after you have read its flagged text |
| `quantlab plan draft`, `freeze`, `show` | The list of intended tests. Needed before any confirmatory test |
| `quantlab register FILE` | Freezes an experiment before it runs |
| `quantlab run E-0001` | Runs it and writes a report |
| `quantlab forward FILE --months 60` | Starts a forward test at the next month end |
| `quantlab forwards` | Progress of forward tests |
| `quantlab reproduce R-0007` | Runs it again, compares every number, and replays it with its original code if the code has changed |
| `quantlab runs` | Lists all runs, including failures |
| `quantlab multiplicity` | Corrects p-values for every idea |
| `quantlab findings` | Lists Codex's findings |
| `quantlab respond F-0001 fixed "how"` | Answers one: fixed, accepted, disputed or deferred |
| `quantlab flag R-0020 capacity_unverified "reason"` | Stops counting a run as tradable. Its report stays |
| `quantlab verify` | Checks every hash in the history |
| `quantlab data yahoo QQQ` | Downloads prices |
| `quantlab export`, `quantlab restore` | Writes the history as text, or rebuilds the database from it |

To run the first experiment on data up to today:

```
quantlab register experiments/sp500_ma12_spy_latest.json
quantlab run E-0028
```

Use the experiment number that `register` prints, if it is a different one.

## Where things are

| Folder | Contents |
|---|---|
| `src/quantlab` | The program |
| `inbox`, `outbox` | Files from Dot, and fix requests for Dot |
| `reviews`, `audits` | Files from Codex, and the kept contents of its archives |
| `experiments` | Experiment files |
| `reports` | One folder per run: `report.html` to read, `report.json` for machines |
| `ledger` | The full history as text |
| `data` | Downloaded prices. Not in Git, because the sources do not all allow sharing |
| `tests`, `tools` | Tests, the independent recalculation, the false-alarm simulations |

## Read next

- [docs/ROUND_1.md](docs/ROUND_1.md): what happened to the first of Dot's ideas
- [docs/ROUND_2.md](docs/ROUND_2.md): corrected fills and the opening-range ideas
- [docs/EXECUTION.md](docs/EXECUTION.md): how orders are filled and what they cost
- [docs/ROUND_3.md](docs/ROUND_3.md): one volume limit for all orders, and the last three ideas that free data can test
- [docs/CODEX_ANSWERS_1.5.md](docs/CODEX_ANSWERS_1.5.md): the full answer to each finding of Codex's fourth audit. The third is in [docs/CODEX_ANSWERS_1.4.md](docs/CODEX_ANSWERS_1.4.md)
- [docs/AUDIT_RESPONSE.md](docs/AUDIT_RESPONSE.md): answers to every finding in Codex's audits, and to a self-audit
- [docs/NUMERICAL_DIFFERENCES.md](docs/NUMERICAL_DIFFERENCES.md): every number that changed
- [docs/FORWARD_TESTS.md](docs/FORWARD_TESTS.md): how prospective experiments work
- [docs/CRITIQUE.md](docs/CRITIQUE.md): what was changed in the original plan, and why
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how it fits together
- [docs/METHODS.md](docs/METHODS.md): every formula, assumption and limit
- [docs/DATA.md](docs/DATA.md): data sources and how they were checked
