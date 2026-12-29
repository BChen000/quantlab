# Architecture

```
Dot ──> inbox/*.json ──> intake ──> database ──> register ──> run ──> reports/R-xxxx ──> Codex
                         checks      history      freeze       │                            │
                                                              │                            v
Yahoo, French library, LEAN ──> data store (hashed files) ────┘                      reviews/*.json
```

## Parts

| Part | Files | Job |
|---|---|---|
| Intake | `intake.py`, `schemas/` | Checks Dot's files idea by idea, removes hidden characters, finds duplicates, sorts ideas |
| Reviews | `reviews.py` | Imports Codex's JSON or zip files, tracks findings and answers |
| Automation | `sync.py`, `dashboard.py` | Imports new files, records forward decisions, shows everything on a local page |
| History | `db.py` | SQLite tables, append-only rules, hash-chained event log, text export |
| Data | `data/` | Downloads, trading calendar, quality checks, saved snapshots |
| Strategies | `strategies/` | Rules, each with a schema for its parameters |
| Engines | `engine/` | A fast vectorised engine and a day-by-day account engine. For orders limited by volume: `orders.py` and `session.py`, each with a slow second version, and `participation.py`, which adds up all fills of each minute separately |
| Statistics | `stats/` | Metrics, tests, corrections |
| Experiments | `experiment.py`, `analysis.py`, `order_analysis.py`, `event_study.py` | Registration, evidence grades, runs, reproduction |
| Forward tests | `prospective.py` | Frozen plans, monthly decision records, one evaluation at the end |
| Test plan | `planning.py` | The frozen list of intended tests |
| Old code | `replay.py` | Takes a run's original code from Git and replays it |
| Labels and counting | `instruments.py`, `accounting.py` | Executable or reference, trial counts, correction for many ideas |
| Reports | `report.py`, `templates/` | JSON for machines, a page and a summary for people |

## Main decisions

**SQLite and Parquet.** One small database file for the history, one compressed file per price download. Nothing runs in the background. The first experiment takes about 5 seconds and the 99-year one about 10.

**Data is addressed by its content.** Each download is stored under the hash of its values. An experiment stores that hash when it is registered. If Yahoo later changes its history, the old experiment still uses the old file, and an altered file is refused.

**A strategy is one function.** It takes the market data and returns target weights on decision days. The fast engine calls it once. The account engine calls it again every day with only the data up to that day, so a rule that peeks ahead makes the two disagree.

**Two engines.** The fast engine works on growth factors. The account engine tracks shares, cash, orders, splits and dividends. They share no calculation code and must agree to one part in a billion on every run.

**Register, then run.** Registering stores the full specification, data hashes, random seed and Git commit under one hash. The run uses exactly that.

**Failures are kept.** A crashed run stays in the history with its error.

**The dashboard only reads.** It listens on this computer only, refuses requests addressed to any other host name, and serves nothing but the page, its data and the report files. Its background job imports files through the same checks as the commands. A lock stops two jobs from writing at once.

## Database tables

| Table | Holds |
|---|---|
| `sources`, `hypotheses`, `hypothesis_sources` | Ideas exactly as submitted, and where they came from |
| `formulations` | Each precise version of the rule |
| `datasets` | Every download: source, dates, hashes, quality results |
| `experiments` | Frozen specifications and evidence grades |
| `runs`, `results` | Every run with its environment, code hash and metrics |
| `trials` | Every parameter set ever tried |
| `window_openings` | Which periods have been looked at, by which experiment |
| `reviews`, `findings`, `finding_responses`, `audits` | Codex reviews tied to the exact result hash, their findings, every answer, and archive contents |
| `downloads` | Every download with its source, even when the data is unchanged |
| `intake_batches`, `intake_rejections`, `clearances` | Files from Dot, ideas that could not be read, and flagged text a person cleared |
| `experiment_data`, `prospective_decisions` | Final data and recorded decisions of forward tests |
| `run_labels` | Track and final evidence grade of each run |
| `run_flags` | Runs that no longer count as tradable, with the reason and the finding |
| `run_tests` | The main test of each run: tail, alpha, interval and all three p-values |
| `trial_windows` | Which window each trial was measured on |
| `test_plans`, `test_plan_items` | Frozen plans: test, skip or duplicate, with reasons and overlaps |
| `events` | Hash-chained log of everything above |

Only a hypothesis status and an unfinished run can be updated. SQLite triggers block every other change, including `REPLACE`. Someone who edits the database file directly can remove the triggers, but `quantlab verify` and the Git copy in `ledger` make that visible.

An older database is upgraded when it is first opened. A copy is saved in `backups` first, and no existing row is changed.

## Adding a strategy

1. Write a function in `strategies/` (`rules.py`, `daily_rules.py`, or `panel_rules.py` for several assets) that takes `(data, params)` and returns weights, with blank rows on days without a decision.
2. Add it to `strategies/registry.py` with a parameter schema and a definition in words.
3. Add a test with a result you worked out by hand.
4. Write an experiment file and register it.

`audit_lookahead` runs on every experiment. It cuts the data at up to 120 dates and checks that no earlier decision changes.

## Adding a data source

Add a function to `data/providers.py` that returns a table with date, open, high, low, close, volume, dividend and split columns. Say in `meta` whether prices are already split-adjusted.
