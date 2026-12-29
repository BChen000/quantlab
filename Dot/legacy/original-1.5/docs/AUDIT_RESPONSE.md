# Audit response

Codex's audit arrived as `QuantLab_Audit.zip` on 23 December 2026: two reviews with seven findings each. It asked for changes on both runs and agreed that both results are inconclusive.

Every piece of evidence was recalculated before anything was changed. Its `check.py` was read, then run, and gave exactly the output in its `check-results.txt`. **All 14 findings describe something real.** The full answers are in the database (`quantlab findings F-0001`) and in `audits/responses.json`.

## Codex's findings

| Finding | Severity | Subject | Answer | Fixed in | Regression tests |
|---|---|---|---|---|---|
| F-0001 | major | The no-trend simulation did not test the executed strategy | Agreed, fixed | `4eed294` | `test_f0001` |
| F-0002, F-0009 | major | A comparison row was stored as the primary trial | Agreed, fixed | `6652264`, `4eed294` | `test_f0002`, `test_s01` |
| F-0003, F-0010 | major | Alpha was ignored outside the power calculation | Agreed, fixed | `4eed294` | `test_f0003` |
| F-0004, F-0011 | minor | One-sided p-values assumed symmetric tails | Agreed, fixed | `4eed294` | `test_f0004` |
| F-0005, F-0012 | note | No frozen list of intended tests | Agreed, fixed | `4eed294` | `test_f0005` |
| F-0006, F-0013 | note | A successful replay did not say whether the code had changed | Agreed, fixed | `4eed294` | `test_f0006` |
| F-0007 | note | Daily and monthly figures were not labelled everywhere | Agreed, fixed | `4eed294` | `test_f0007` |
| F-0008 | major | Same-close fills are hypothetical | Remedy agreed, category disputed | `6652264` | `test_f0008` |
| F-0014 | minor | The opening fee was dropped when trading at the first close | Agreed, fixed | `4eed294` | `test_f0014` |

### The one disagreement

F-0008 is filed under look-ahead. It is not look-ahead: each decision uses data up to that close and nothing after it, and the audit that cuts the data at 119 dates confirms it. What is wrong is the fill. Nobody can trade at a price that is only known once trading has stopped. The remedy is the same either way, and Codex's own text describes it correctly.

### Points made only in Codex's README

| Point | Answer |
|---|---|
| A lower historical drawdown is not proof of crash protection | Agreed. The drawdown interval against buy and hold on SPY includes zero |
| A one-month delay gives 9.25% a year and a worst fall of 51.10% | Confirmed. Now shown beside the reference label |
| `fetch` reuses cached data by default | Fixed in 1.1 (S-10): live sources are downloaded again at registration |
| Use the latest SPY extension only as a robustness check | Agreed. The program grades it C and exploratory |
| Future registrations could not be completed | Fixed in 1.1 (S-07), see [FORWARD_TESTS.md](FORWARD_TESTS.md) |
| One test was skipped without an optional package | The reference values are now stored in the test, so nothing is skipped |
| Mac installation and live data are unverified | The Mac installation is still untested. Yahoo's live format was checked by hand, see [DATA.md](DATA.md) |

## Second audit, version 1.2

Codex reviewed R-0007 and R-0008 and approved both as records of inconclusive experiments. Its two review files are in the history. They were rebuilt from the text ChatGPT printed, and their size and SHA-256 match the originals.

| Finding | Answer |
|---|---|
| F-0015: the timing shift moved the last signal, which is never held, so the number of months held could change | Correct and fixed. The SPY p-value goes from 0.0448 to 0.0487, the figure Codex calculated. The main test does not use it. Test: `test_shifting_signals_never_changes_the_number_of_months_held` |
| F-0016: keep the reference-only label on the 1927 to 2026 run | Agreed. The label stays |
| `--history-from` replaced the shipped history with the older one, and the 1.2 runs were left only in a backup | Correct and fixed. If the old folder holds nothing new, nothing is changed. If it does, its history is used, and the installer names every run that is now only in the backup. The two histories are not merged, because both can use the same run numbers for different runs |
| Do not freeze the draft plan as it stands | Agreed. The round 1 plan was edited idea by idea first |
| DOT-I3.1 overlaps with H-0001 | Recorded in the plan and in the report |

## Third audit, version 1.3

`QuantLab_13_Review.zip` arrived on 25 December 2026: six reviews with nine findings. It approves five runs and asks for changes to R-0020. Its scripts were read but not run. Its figures were recalculated from the raw data. **All nine findings are right in substance.** One detail in F-0022 is not. The full answers are in [CODEX_ANSWERS_1.4.md](CODEX_ANSWERS_1.4.md).

| Finding | Run | Severity | Subject | Answer |
|---|---|---|---|---|
| F-0017 | R-0015 | note | Say how often the learned rule differs from the simple one | Fixed. 3 of 218 decisions. Reports now show this for every comparison |
| F-0018 | R-0016 | minor | The timing test said "daily returns" on monthly data | Fixed. Only the label was wrong |
| F-0019 | R-0016 | note | Keep it as reference, and equal to fixed momentum | Accepted. All 1,144 decisions are equal |
| F-0020 | R-0017 | note | R-0007 and R-0017 are one piece of evidence | Fixed. The program now finds such pairs itself |
| F-0021 | R-0018 | note | Keep the every-night comparison visible | Accepted |
| F-0022 | R-0019 | minor | A timing proxy, with no matched control | Fixed with two new experiments. The original timing was in the report, as "Trade at the signal close". The matched control was missing |
| F-0023 | R-0020 | **major** | Fills ignore order size | Fixed with a new order engine and a corrected experiment |
| F-0024 | R-0020 | minor | Not the original idea, and random levels missing | Fixed. The label is clear, and 199 versions with moved levels were run |
| F-0025 | R-0020 | minor | Idle cash, the 5-point haircut and November 2026 | Fixed, all three |

### F-0023 in detail

The finding is correct. On 14 October 2023 the account "bought" 372.82 BTC at one price, on a day when 421.72 BTC changed hands on the exchange. 138 of 156 position changes were above 1% of the day's volume and 89 above 5%.

- **R-0020** is now marked reference only, with a link to the finding. Its report and numbers are unchanged. It still counts as an attempt in the correction for luck.
- **The engine** came first. [EXECUTION.md](EXECUTION.md) says what it does and how it was tested.
- **The corrected test** (E-0009) was registered before it ran, with the same signal, settings and dates. Holding and the channel rule trade under the same limits.
- **The result** hardly moves: 49.0% a year instead of 51.5%, still no proven difference from holding (p = 0.46). What changes is the reading. Costs double, about $100,000 is the largest workable size, and five of 62 trades make the whole profit. See [ROUND_2.md](ROUND_2.md).
- **Later runs** without the new engine get a size check and become reference only if their orders are too large.

### Points made only in the audit's README

| Point | Answer |
|---|---|
| Model cash without interest as a separate case | Done. It is the main case, and the Treasury bill rate is the second one |
| Fix sizes, fees, waiting time and partial fills before seeing results | Done. They are in the registered files |
| Keep zero-volume minutes apart | Done. They fill nothing and are 9.8% of all minutes |
| Same limits for every comparison | Done, for holding, rivals, random levels and matched mixes |
| Check by hand an empty minute, a partial fill, a minute with stop and target | Done, in `tests/test_order_engine.py` |
| Start with one opening-range rule and a fixed session | Done. DOT-Y3.1 has no variations |
| Compare with the same clock times | Done, in every opening-range report |
| UTC and New York are different hypotheses | Two experiments. Both count, so the idea's p-value is doubled |
| Count every later variation | Done: 66 rules, 91 combinations of rule and market |
| Keep SPY after March 2021 unused | Still unused |
| Do not take overlap with the broad market as confirmation | Agreed |
| Keep a separate folder if the older history has diverged | Agreed, and now in the README. The installer still names every run that would only be in the backup |

### Mistakes found on our side while building 1.4

| Mistake | Effect | Found by |
|---|---|---|
| Dividends of SPY counted as price moves in the volatility used for market impact | None. Fixed before anything was registered | `tools/independent_check_orders.py` in a rehearsal |
| Leaving out trades mixed two scales when the account is refilled | Side table of R-0024 and R-0026 to R-0029 | Reading the first results: a Sharpe ratio jumped from -5.5 to -0.4 |
| The sentence on workable size could name the wrong size | One sentence in R-0021 to R-0029 | Reading the first results |

The last two were fixed and the nine experiments ran again as R-0030 to R-0038. All main results are identical. Both sets are kept.

## Fourth audit, version 1.4

`QuantLab_14_Review.zip` arrived on 25 December 2026: nine reviews with twenty findings. It approves R-0030, R-0031 and R-0032 and asks for changes to the six opening-range runs. Its scripts were read but not run. Its counts were recalculated from the saved fills and all agree. **All twenty findings are right.** The full answers are in [CODEX_ANSWERS_1.5.md](CODEX_ANSWERS_1.5.md), the new results in [ROUND_3.md](ROUND_3.md).

| Finding | Run | Severity | Subject | Answer |
|---|---|---|---|---|
| F-0026 | R-0030 | note | Workable size depends on the assumptions | Fixed, wording |
| F-0027 | R-0030 | minor | Leaving out trades is not a new simulation | Fixed, wording |
| F-0028 | R-0031 | minor | The order at the open knew the volume of the day | Fixed. The main result does not change |
| F-0029 | R-0031 | minor | The main test was drawn twice with different seeds | Fixed |
| F-0030 | R-0032 | note | Keep it as reference | Accepted |
| F-0031, F-0034, F-0037, F-0039, F-0041, F-0044 | R-0033 to R-0038 | **major** | Purchase and stop each used up to 10% of the same minute | Fixed with one shared limit and six corrected experiments. No verdict changes |
| F-0032, F-0035, F-0038, F-0040, F-0042, F-0045 | R-0033 to R-0038 | minor | When the target starts, and fills below the stop | Fixed. The target used an average price from the future |
| F-0033, F-0036 | R-0033, R-0034 | minor | Matching clock times is not a test of net results | Fixed. It is labelled a diagnostic, and a net comparison is new |
| F-0043 | R-0037 | note | It splits one risk budget | Fixed, wording |

## Self-audit, version 1.1

These defects were found by trying to break version 1.0, before Codex's audit had been read. S-01, S-07, S-10 and S-12 overlap with it.

| ID | Defect | Effect on results | Fix | Test |
|---|---|---|---|---|
| S-01 | The primary rule's trial record came from the shorter window used to compare lengths: 261 months instead of 267 for SPY, 1,187 instead of 1,193 for the US market | Deflated Sharpe slightly off | Recorded from the registered window | `test_s01` |
| S-02 | The same rule was counted twice when a default was written out (`offset_days: 0`). The walk-forward rule was not counted. Reruns added rows | Trial count wrong in content | Rules are put in one standard form. Walk-forward counts as one rule. Only the latest run of an experiment counts | `test_s02` (3 tests) |
| S-03 | SQL `REPLACE` could overwrite rows that were meant to be append-only | None known | A trigger on every table and every unique key refuses it | `test_s03` (all 22 tables) |
| S-04 | The correction for many ideas used one-sided p-values while the verdict used two-sided ones, and counted two experiments on one idea as two ideas | Corrected p-values too small | Same two-sided p-value as the verdict, 1 if the result went the wrong way. One row per idea, with a Bonferroni step for several tests of the same idea | `test_s04` (3 tests) |
| S-05 | `accept_survivorship_bias` also unblocked ideas whose text was flagged as aimed at an AI | None | The override only applies to stock lists. Flagged text needs `quantlab clear` with a reason | `test_s05` (2 tests) |
| S-06 | Renaming the market label made old data count as fresh. Two experiments could both claim the same fresh window. A crashed run did not count as having seen the data | None. No experiment had grade B | Market comes from the symbol. The grade is checked again at run time. A window counts as opened when a run starts | `test_s06` (3 tests) |
| S-07 | Forward tests could be registered but never finished, and trying to run one logged a false failure | None | Complete mechanism, see [FORWARD_TESTS.md](FORWARD_TESTS.md) | 10 tests in `test_tracks_and_prospective.py` |
| S-08 | One badly formatted idea rejected the whole file, so 1 of Dot's 38 could block the other 37 | None | Each idea is checked on its own. Refused ones still count in the correction | `test_s08` |
| S-09 | If two sources returned identical data, the report named the wrong one | None yet | Every download is recorded with its source | `test_s09` |
| S-10 | Registering an experiment on live data could silently use an old download | None yet | Live sources are downloaded again at registration | `test_s10` |
| S-11 | The result hash included rounding noise, so it could differ between computers with identical results | Hash only | Noise moved outside the hashed result | `test_s11` |
| S-12 | The 1927 to 2026 history was corrected and presented together with the tradable SPY test | Presentation | The program labels each experiment executable or reference. Reference runs never enter the correction, cannot be confirmatory, and carry a notice | `test_tracks`, `test_reference_runs_never_reach_the_correction_or_a_claim` |

While testing S-07, a further error turned up in the new code: a 36-month plan produced only 35 months of returns and would have failed after three years. Forward tests now start at a month-end decision and count months of returns.

## Original results

- Reports for R-0001 to R-0006 are unchanged, byte for byte, and so are their database rows.
- `quantlab reproduce` takes each run's original code from Git and replays it. All six match bit for bit.
- With the current code, every difference has a documented reason. They are listed in [NUMERICAL_DIFFERENCES.md](NUMERICAL_DIFFERENCES.md).
- R-0007 and R-0008 repeat the same two frozen experiments with version 1.2. Codex's `check.py` functions pass on R-0007. For R-0008 the rule's growth is 9.823131%, the figure Codex calculated with the opening fee included.
- No verdict changed and no parameter was tuned.

## Known limits that remain

- **Someone with the database file** can remove triggers. `quantlab verify` detects changes to ideas, experiments, results and data through hashes, but a person who rewrites the whole chain and the Git copy together would not be caught.
- **On-time recording** relies on your Mac's clock.
- **The rule check** in forward tests compares decisions on the history known at registration. An edit that only changes behaviour in situations that never occurred there would pass, but its later decisions would still be compared with the recorded ones.
- **`family`** comes from Dot. A mislabelled family can hide that a window was already opened by a similar idea.
