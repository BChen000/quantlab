# Cycle 19 frozen protocol, 2026-12-28, written before any of this was computed
Known: gross profit by assets works in small stocks in this project's sample, in a second build of it, and in two long university series (test 68). The study behind it reports that mixing it with cheapness works better than either.
Same engine, stocks, dates, costs and fake signals as cycle 13.

## Score C: cheapness, 4 signals, equal weight, at least 2 needed. High is good.
1 book equity by market value; 2 latest quarterly net income times four, by market value; 3 operating cash flow of the last 10-K by market value; 4 latest quarterly sales times four, by market value. Market value is weighted average shares in the latest report times the price as traded on the ranking day. None of these has been scored in this project.
- Test 69: Score C, top minus bottom fifth, before costs.
- Test 70: gross profit rank and Score C averaged half and half, top fifth after costs against similar stocks. Shown next to gross profit alone on the same companies.

## A version one person could run (simulation, not a test, one design only)
$10,000, 40 stocks. Every 63 trading days: rank by gross profit by assets inside industry groups (2-digit SIC), buy from the top down, at most 4 per industry group, equal dollars, whole shares, stocks trading $0.2M to $20M a day at $2+. Keep a stock while it stays in the top 40%. Half the modelled spread per trade, no commission, idle cash earns nothing. No borrowing, no shorting, no taxes. Compared with $10,000 spread over all the same ranked small stocks before costs. Three start dates one month apart, and 100 random picks of 40 from the top fifth to show luck.
