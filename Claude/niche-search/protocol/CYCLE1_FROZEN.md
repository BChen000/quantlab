# Independent alpha search, cycle 1 frozen protocol
Written 2026-12-27 before any return, revenue figure or signal-outcome pair was computed.
Researcher: Claude, independent of Dot. No file from Dot's holdout was read. CALM is untouched.

## Hard limits
- Nothing dated after 2022-12-31 is requested, displayed or stored. Web queries carry an upper date bound where the source allows one. SEC XBRL files cannot be bounded, so rows filed after 2022-12-31 are dropped in the page before anything is shown.
- No SPY or other protected benchmark. The benchmark is an equal-weight basket built from the stock panel: close >= $3 and trailing 60-day median dollar volume between $1M and $20M, rebalanced monthly, formed on the prior month end.
- No purchases, brokerage, orders.

## Companies (20) and what each depends on
RICK Texas nightclub alcohol; CORT Korlym; ACAD Nuplazid; SUPN Trokendi/Oxtellar; VNDA Hetlioz/Fanapt; PCRX Exparel; IRMD MRI-safe pumps; STAA implantable lenses; LMAT vascular devices; TNDM insulin pumps; GKOS iStent; PLOW snowplows; CMP de-icing salt; CSV funerals; PBT, SJT, SBR royalty trusts; IIIN steel wire strand; UFI polyester yarn; CULP mattress fabric.
None appears in Dot's lists (CALM ACEL SIGA DAR HDSN MCRI MGPI GTN MATX GPRE KEX SND UAN LXU RRR SPH).
Selection bias: chosen in 2026 by a model that knows broadly how these companies fared, from a panel that contains almost only companies still listed. Both push results upward.

## Cycle 1 families
A. FDA drug reports. c(q) = FAERS reports naming the brand, by first received date. s(q) = ln[(c(q)+5)/(c(q-4)+5)] minus the same for q-1. Available on FDA's listed posting date (2019Q1 on); before that, quarter end + 180 days. Direction +. Names CORT ACAD SUPN VNDA PCRX.
   Business target: quarter q+1.
B. FDA device reports. Window for quarter q = last month of q-1 plus first two months of q. Same formula. Available on the last day of q (FDA: each monthly update covers reports through the prior month end). Two-sided. Names IRMD STAA LMAT TNDM GKOS. Business target quarter q.
C. Texas alcohol receipts. RICK's Texas permit holders. First two months of q against the same months a year earlier, log growth, minus the same for q-1. Available on the last day of q (returns due the 20th; exact posting dates not documented, FLAG). Direction +. Business test uses all RICK permits; return test uses only locations with receipts in both years. Target quarter q.
F. Royalty trusts. s(m) = ln[P(m)/P(m-1)], P = Henry Hub for SJT, WTI for PBT, average of the two log changes for SBR. Available on the last day of month m. Payout is set about two months later. Direction +. 2003-01 to 2022-11. No revenue test.

## Outcomes
Business: d(q) = ln(Rev q / Rev q-4) minus the same for q-1, first-filed values from SEC XBRL filed by 2022-12-31. This is the change that a "growth stays the same" forecast misses.
Return: buy at the first open after the availability date, sell at the open 30 trading days later, minus the basket's return over the same opens. F uses 20 trading days so windows do not overlap. Windows that would end after 2022-12-30 are dropped.

## Statistics
Per name Spearman correlation, pooled as the observation-weighted mean across names, names with fewer than 12 observations dropped. Primary p from 10,000 within-name random permutations. Circular-shift p reported as a robustness check. One primary business test and one primary return test per family.
Trading rule for reporting: long when s has the predicted sign (B: long when s < 0 and long when s > 0 both reported, neither primary), otherwise cash. Cost 0.50% per side.
Halves: up to 2016-12-31 and after.

## Multiple testing
Holm across every primary test of every cycle of this search, updated at the end. Also shown with Dot's 50 recorded comparisons added to the count.

## Promotion rule
A family is a lead only if: Holm p < 0.05 for returns; correct sign in both halves; mean net excess return per trade > 0 and larger than always-long over the same windows; at least 30 trades; no single trade supplies more than 25% of the total. Otherwise it is recorded as a failure.
No parameter may be changed after results are seen. Any later variant is a new test and is counted.
