# Numerical differences

Made by `python tools/document_differences.py`. For each earlier run it does two things:

1. Takes the original code out of Git, runs it on the saved data, and compares the result hash.
2. Runs the current code and lists every value that differs by more than one part in a million.
   It stops with an error if a difference has no documented reason.

## Why values changed

| Reason | Affects |
|---|---|
| **The opening fee now counts when trading at the signal close** (Codex F-0014) | Every figure of the 1927 to 2026 runs, by a tiny amount, and the same-close row of the SPY runs. SPY headline figures do not change, because SPY trades at the next open |
| **Timing tests now replay the executed strategy** (Codex F-0001) | Signal shift and no-trend simulations |
| **One-sided p-values now come from signed draws** (Codex F-0004, F-0011) | `p_value_one_sided` is replaced by `p_value_greater` and `p_value_less` |
| **Trial records corrected** (Codex F-0002, F-0009 and self-audit S-01, S-02) | `trials` and the deflated Sharpe ratio |
| Side tables fixed before version 1.0 was delivered | Cash haircut rows and the best-of-grid test in R-0001 and R-0002 |
| **The timing shift no longer rotates the last signal** (Codex F-0015) | The signal shift p-value of every moving-average run |
| **No range when two rules differ in too few months to test** (found while checking round 1) | Two comparison rows, in R-0009 and R-0011. Their first version showed a meaningless range of trillions |
| **The timing test names the real return frequency** (Codex F-0018) | One label in the monthly US market runs. No number changes |
| **Side tables fixed before version 1.4 was delivered** | R-0021 to R-0029: leaving out trades with a refilled account, and the largest workable size |
| **The first comparison row shows the main test itself** (Codex F-0029) | The interval and p-value of one row in R-0022 and R-0031, and in the replaced opening-range runs. It was the same test with another random seed |
| **An order at the open no longer uses the volume of the same day** (Codex F-0028) | Side tables of the SPY order tests with very large accounts. The headline figures do not change, because the limit never mattered there |
| New field, version label | Values that did not exist before |

No verdict changed. No parameter was changed or tuned.

The twelve opening-range runs R-0024 to R-0029 and R-0033 to R-0038 used fill rules that version 1.5 replaced (Codex F-0031 to F-0045). The current code refuses them, so only their original code is run here. Their corrected experiments are E-0018 to E-0023, compared in [ROUND_3.md](ROUND_3.md).

R-0015 to R-0020 repeat the six round 1 tests of R-0009 to R-0014 with the final version. Apart from the two comparison rows, their results are identical. R-0030 to R-0038 do the same for the nine experiments of round 2. R-0039 and R-0040 repeat the two daily ones of them, E-0009 and E-0010, with version 1.5.

Largest change is relative to the larger of the two values, or to 0.1 for values smaller than that.

## R-0001

Original code (commit `04bab6a`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 20 | - |
| One-sided p-values now come from signed draws | 1 | - |
| Side tables fixed before version 1.0 was delivered | 14 | 54.59% |
| The opening fee now counts when trading at the signal close | 6 | 0.03% |
| Timing tests now replay the executed strategy | 13 | 19.85% |
| Trial records corrected | 4 | 0.61% |

No headline value changed.

| Other value | Original | Now |
|---|---:|---:|
| `inference/signal_shift_test/p_value` | 0.0411985 | 0.0486891 |
| `inference/no_trend_simulations/0/observed_sharpe_difference` | 0.250342 | 0.200653 |
| `inference/no_trend_simulations/0/p_value` | 0.00509949 | 0.010399 |
| `inference/no_trend_simulations/1/p_value` | 0.0124988 | 0.0266973 |
| `inference/primary_test/p_value_one_sided` | 0.181332 | gone |
| `inference/deflated_active_sharpe/probability_above_luck` | 0.462925 | 0.460103 |

## R-0002

Original code (commit `04bab6a`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 19 | - |
| One-sided p-values now come from signed draws | 1 | - |
| Side tables fixed before version 1.0 was delivered | 22 | 50.49% |
| The opening fee now counts when trading at the signal close | 478 | 0.32% |
| Timing tests now replay the executed strategy | 11 | 0.50% |
| Trial records corrected | 6 | 5.88% |

| Headline value | Original | Now |
|---|---:|---:|
| Rule, return a year | 0.09823684 | 0.09823131 |
| Rule, Sharpe | 0.55208873 | 0.55204464 |
| Buy and hold, return a year | 0.10213886 | 0.10213332 |
| Buy and hold, Sharpe | 0.44556955 | 0.44554084 |
| Main test, Sharpe difference | 0.10656385 | 0.10654846 |
| Main test, interval low | -0.09670421 | -0.09674531 |
| Main test, interval high | 0.30983191 | 0.30984223 |

| Other value | Original | Now |
|---|---:|---:|
| `inference/no_trend_simulations/0/observed_sharpe_difference` | 0.107085 | 0.106548 |
| `inference/no_trend_simulations/1/p_value` | 0.0205979 | 0.0206979 |
| `inference/primary_test/p_value_one_sided` | 0.132537 | gone |
| `inference/deflated_active_sharpe/trials` | 16 | 17 |
| `inference/deflated_active_sharpe/probability_above_luck` | 0.536811 | 0.535222 |

## R-0003

Original code (commit `2b276aa`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 18 | - |
| One-sided p-values now come from signed draws | 1 | - |
| The opening fee now counts when trading at the signal close | 6 | 0.03% |
| Timing tests now replay the executed strategy | 13 | 19.85% |
| Trial records corrected | 4 | 0.61% |

No headline value changed.

| Other value | Original | Now |
|---|---:|---:|
| `inference/signal_shift_test/p_value` | 0.0411985 | 0.0486891 |
| `inference/no_trend_simulations/0/observed_sharpe_difference` | 0.250342 | 0.200653 |
| `inference/no_trend_simulations/0/p_value` | 0.00509949 | 0.010399 |
| `inference/no_trend_simulations/1/p_value` | 0.0124988 | 0.0266973 |
| `inference/primary_test/p_value_one_sided` | 0.181332 | gone |
| `inference/deflated_active_sharpe/probability_above_luck` | 0.462925 | 0.460103 |

## R-0004

Original code (commit `2b276aa`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 18 | - |
| One-sided p-values now come from signed draws | 1 | - |
| The opening fee now counts when trading at the signal close | 497 | 0.32% |
| Timing tests now replay the executed strategy | 11 | 0.50% |
| Trial records corrected | 6 | 5.88% |

| Headline value | Original | Now |
|---|---:|---:|
| Rule, return a year | 0.09823684 | 0.09823131 |
| Rule, Sharpe | 0.55208873 | 0.55204464 |
| Buy and hold, return a year | 0.10213886 | 0.10213332 |
| Buy and hold, Sharpe | 0.44556955 | 0.44554084 |
| Main test, Sharpe difference | 0.10656385 | 0.10654846 |
| Main test, interval low | -0.09670421 | -0.09674531 |
| Main test, interval high | 0.30983191 | 0.30984223 |

| Other value | Original | Now |
|---|---:|---:|
| `inference/no_trend_simulations/0/observed_sharpe_difference` | 0.107085 | 0.106548 |
| `inference/no_trend_simulations/1/p_value` | 0.0205979 | 0.0206979 |
| `inference/primary_test/p_value_one_sided` | 0.132537 | gone |
| `inference/deflated_active_sharpe/trials` | 16 | 17 |
| `inference/deflated_active_sharpe/probability_above_luck` | 0.536811 | 0.535222 |

## R-0005

Original code (commit `6652264`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 89 | - |
| One-sided p-values now come from signed draws | 1 | - |
| The opening fee now counts when trading at the signal close | 6 | 0.03% |
| Timing tests now replay the executed strategy | 13 | 19.85% |
| Version label | 1 | - |

No headline value changed.

| Other value | Original | Now |
|---|---:|---:|
| `inference/signal_shift_test/p_value` | 0.0411985 | 0.0486891 |
| `inference/no_trend_simulations/0/observed_sharpe_difference` | 0.250342 | 0.200653 |
| `inference/no_trend_simulations/0/p_value` | 0.00509949 | 0.010399 |
| `inference/no_trend_simulations/1/p_value` | 0.0124988 | 0.0266973 |
| `inference/primary_test/p_value_one_sided` | 0.181332 | gone |

## R-0006

Original code (commit `6652264`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 51 | - |
| One-sided p-values now come from signed draws | 1 | - |
| The opening fee now counts when trading at the signal close | 500 | 0.32% |
| Timing tests now replay the executed strategy | 28 | 0.50% |
| Version label | 1 | - |

| Headline value | Original | Now |
|---|---:|---:|
| Rule, return a year | 0.09823684 | 0.09823131 |
| Rule, Sharpe | 0.55208873 | 0.55204464 |
| Buy and hold, return a year | 0.10213886 | 0.10213332 |
| Buy and hold, Sharpe | 0.44556955 | 0.44554084 |
| Main test, Sharpe difference | 0.10656385 | 0.10654846 |
| Main test, interval low | -0.09670421 | -0.09674531 |
| Main test, interval high | 0.30983191 | 0.30984223 |

| Other value | Original | Now |
|---|---:|---:|
| `inference/no_trend_simulations/0/observed_sharpe_difference` | 0.107085 | 0.106548 |
| `inference/no_trend_simulations/1/p_value` | 0.0205979 | 0.0206979 |
| `inference/primary_test/p_value_one_sided` | 0.132537 | gone |
| `inference/deflated_active_sharpe/probability_above_luck` | 0.535255 | 0.535222 |

## R-0007

Original code (commit `4eed294`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 5 | - |
| The timing shift no longer rotates the last signal, which is never held | 3 | 3.91% |
| Version label | 1 | - |

No headline value changed.

| Other value | Original | Now |
|---|---:|---:|
| `inference/signal_shift_test/p_value` | 0.0447761 | 0.0486891 |

## R-0008

Original code (commit `4eed294`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 5 | - |
| The timing shift no longer rotates the last signal, which is never held | 3 | 0.83% |
| Version label | 1 | - |

No headline value changed.

| Other value | Original | Now |
|---|---:|---:|
| `inference/signal_shift_test/p_value` | 0.0108878 | 0.0100587 |

## R-0009

Original code (commit `5bd1fcf`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 13 | - |
| No range is given when two rules differ in too few months to test | 3 | - |
| Version label | 1 | - |

No headline value changed.

## R-0010

Original code (commit `5bd1fcf`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 13 | - |
| The timing test now names the real return frequency | 1 | - |
| Version label | 1 | - |

No headline value changed.

## R-0011

Original code (commit `5bd1fcf`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 13 | - |
| No range is given when two rules differ in too few months to test | 3 | - |
| Version label | 1 | - |

No headline value changed.

## R-0012

Original code (commit `5bd1fcf`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 9 | - |
| Version label | 1 | - |

No headline value changed.

## R-0013

Original code (commit `5bd1fcf`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 5 | - |
| Version label | 1 | - |

No headline value changed.

## R-0014

Original code (commit `5bd1fcf`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 9 | - |
| Version label | 1 | - |

No headline value changed.

## R-0015

Original code (commit `9334cc3`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 11 | - |
| Version label | 1 | - |

No headline value changed.

## R-0016

Original code (commit `9334cc3`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 11 | - |
| The timing test now names the real return frequency | 1 | - |
| Version label | 1 | - |

No headline value changed.

## R-0017

Original code (commit `9334cc3`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 11 | - |
| Version label | 1 | - |

No headline value changed.

## R-0018

Original code (commit `9334cc3`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 8 | - |
| Version label | 1 | - |

No headline value changed.

## R-0019

Original code (commit `9334cc3`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 5 | - |
| Version label | 1 | - |

No headline value changed.

## R-0020

Original code (commit `9334cc3`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 8 | - |
| Version label | 1 | - |

No headline value changed.

## R-0021

Original code (commit `46e9602`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 10 | - |
| Side tables fixed before version 1.4 was delivered: leaving out trades with a refilled account, and the largest workable size | 1 | - |
| Version label | 1 | - |

No headline value changed.

## R-0022

Original code (commit `46e9602`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 12 | - |
| Side tables fixed before version 1.4 was delivered: leaving out trades with a refilled account, and the largest workable size | 37 | 17.77% |
| The check of earlier fills now also looks at moments inside a buying window | 1 | 0.05% |
| Version label | 1 | - |
| When the first comparison rule is the main test, its row now shows the main test itself | 3 | 1.27% |

No headline value changed.

## R-0023

Original code (commit `46e9602`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 3 | - |
| Version label | 1 | - |

No headline value changed.

## R-0024

Original code (commit `46e9602`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0018.

## R-0025

Original code (commit `46e9602`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0019.

## R-0026

Original code (commit `46e9602`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0020.

## R-0027

Original code (commit `46e9602`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0021.

## R-0028

Original code (commit `46e9602`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0022.

## R-0029

Original code (commit `46e9602`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0023.

## R-0030

Original code (commit `e54a568`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 8 | - |
| Version label | 1 | - |

No headline value changed.

## R-0031

Original code (commit `e54a568`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| An order at the open no longer looks at the volume of the whole day | 36 | 17.77% |
| New field | 10 | - |
| The check of earlier fills now also looks at moments inside a buying window | 1 | 0.05% |
| Version label | 1 | - |
| When the first comparison rule is the main test, its row now shows the main test itself | 3 | 1.27% |

No headline value changed.

## R-0032

Original code (commit `e54a568`): the stored result matches **bit for bit**.

| Reason | Values | Largest change |
|---|---:|---:|
| New field | 3 | - |
| Version label | 1 | - |

No headline value changed.

## R-0033

Original code (commit `e54a568`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0018.

## R-0034

Original code (commit `e54a568`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0019.

## R-0035

Original code (commit `e54a568`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0020.

## R-0036

Original code (commit `e54a568`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0021.

## R-0037

Original code (commit `e54a568`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0022.

## R-0038

Original code (commit `e54a568`): the stored result matches **bit for bit**.

The current code does not run it, because its fill rules were replaced. Corrected experiment: E-0023.


## December 26, 2026 — isolated engineering audit candidate

The original 1.5 archive, its reports, and Git objects remain unchanged. Corrected computations receive new run IDs. The review import appends records only. No new research, fresh market data, holdout access, prospective activation, or trading occurred.

- Secondary HAC regression now detects rank failures, nonunique/misaligned return intervals, invalid standard errors and residual RMS below 64 machine epsilons times its fitted/outcome scale. Degenerate inference is null with reason. Valid pre-existing HAC estimates retain their algorithm; two-sided normal p is a secondary diagnostic, not a new registered test or search-family member.
- Intraday minute-opening exposure replays actual fills and cash/marks and is distinct from end-of-day holdings. Full-sample constant-weight exposure matching is descriptive, not a causal trading signal. Rebuild the comparator separately with its own fees; report requested versus realized exposure. For shifted trades report raw eligible/attempted/entered/missed/flat-to-flat and still-open counts and paired denominators; paired shift means are supporting diagnostics, not a rescue of a registered primary test.
- Report reproducibility, adjusted evidence, and performance net of modeled costs separately. The adjusted result refers to the selected hypothesis-stage run, not to every individual run. Reference/proxy and exploratory runs cannot support execution. The old Bitstamp daily aggregate has no transaction-minute freshness metadata; new daily Bitstamp tests without minute coverage are reference-only. Zero-volume carried minute marks are not transaction prices.
- The sealed audit copy disables provider fetching and automatic missing-data restoration, blocks prospective activation and US equity asset snapshots extending past March 2021, and performs metadata-only history verification. The SPY risk verdict helper is tested on synthetic values but is not a registered/active study.
- Missing minute snapshot: BTCUSD SHA-256 e9247ca4f9f7ac6d4ecc2273b9e37065335bceb5f8e1666e287461b75a94eb7d; 24 runs depend on it and must remain quarantined from new replay. The original archive's committed fill logs may be recovered as opaque Git blobs in an evidence copy. A missing dataset is never silently replaced.
