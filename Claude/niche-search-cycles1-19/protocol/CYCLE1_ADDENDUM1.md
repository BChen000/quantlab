# Cycle 1 addendum 1, written after raw data arrived and before any statistic was computed
1. Revenue labels. RICK's quarters ended 2012-12-31 and 2014-12-31 first appear in SEC data with the prior year's number. When a period's first-filed value exactly equals the year-earlier value, the next distinct filed value is used. Affected: only those two.
2. Launch rule for families A and B. A signal for quarter q exists only if the counts for q-5 to q total at least 20 reports. The first quarter usable is five quarters after the first report. Without this, products not yet launched would create fake zero signals.
3. Fiscal period ends are mapped to the nearest calendar quarter end within 10 days. The first of any duplicates is used.
4. Q4 revenue = full year minus nine months, both as first filed.
