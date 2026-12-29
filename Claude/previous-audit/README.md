# QuantLab audit package, 27 December 2026

- `DOT_INSTRUCTIONS.md`: send this to Dot. Ranked bugs, corrected results, next tests.
- `engine/orig`: untouched copies of the audited code. `engine/fixes`: proposed replacements (not installed anywhere). `engine/patches`: the differences.
- `realdata`: my reimplementation of E1 to E9 and every follow-up check, with logs. `AUDIT_PLAN.md` lists what was planned before results and what was added after. No market data is included.

Run the tests, offline, from `engine` (Python 3.10+, NumPy):

    python3 -B test_fixes.py                    # 20 pass
    QL_TARGET=orig python3 -B test_fixes.py     # fails on the original code, by design

Rerun the real-data checks on the Mac: `load.py` expects the project at `~/mnt/QuantLab-audit-20261226` and a working folder at `~/audit`; edit those two paths at the top, then run `load.py`, `repro.py`, `repro2.py`, and the rest in any order. `repair4.py` needs `repair3.py` beside it.

Environment: tests on Python 3.13.18, NumPy 2.5.3, networking disabled. Real data on Python 3.10.12, NumPy 2.2.6, pandas 2.3.3, inside the Mac, project mounted read-only. Seeds are in the code.
