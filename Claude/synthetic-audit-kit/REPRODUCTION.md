# How to reproduce the archive review

Open the audit brief first. This is a small, offline comparison kit. The M3 project remains the place to check for newer versions. Everything here is synthetic. No data loader, market history, holdout, private key, broker integration or launcher from the original project is included.

## Contents and trust boundary

The seven archived sources in `fixtures` are unmodified copies from the two directories in the saved synthetic ZIP, flattened into one directory for imports. They are the replay engine, original unit tests, hand reference, randomized reference, integration schedule, statistical helper and JavaScript calibration. The three new files are `audit_probes.py`, `test_audit_contracts.py` and `search_placebo.py`. The original ZIP hash and key file hashes are in the brief. Use `SHA256SUMS` to compare the kit’s contents against this snapshot. Verify the source separately on the Mac.

The original archive matched its recorded SHA-256. All 22 files listed by its two manifests matched both size and digest. This establishes consistency with the saved version. It says nothing about subsequent work or untested behavior.

## Running the synthetic checks

First review the code. Start an independently verified offline sandbox with read access only to your verified code copies and the required local runtime. Keep all write access outside the project. Run the following commands **inside that boundary** from the copied `fixtures` folder with Python 3.10 or later. The Python flags alone do not provide isolation. Leave assertions enabled. Run each command separately so a deliberate failure cannot mask other results.

```sh
python3 -B -E -s -S test_replay.py
python3 -B -E -s -S synthetic_statistical_gate.py
python3 -B -E -s -S independent_reference.py
python3 -B -E -s -S independent_randomized_oracle.py
python3 -B -E -s -S synthetic_replay_integration.py
python3 -B -E -s -S audit_probes.py
python3 -B -E -s -S test_audit_contracts.py
```

The last command should exit 1 on the archived version. Of seven test methods, three pass and four fail. There are six failing assertions because two methods each exercise two bad inputs. The missing-endpoint test expresses a proposed study requirement. A separate validated wrapper could enforce it while leaving the generic helper unchanged. The probes print observations without issuing an approval decision.

If a reviewed local NumPy is already available in the isolated environment, run the optional, independent search demonstration.

```sh
python3 -B -I search_placebo.py
```

## Interpreting the logs

- `archived_tests.txt` covers 22 original tests, the five-fill reference, 500 randomized books, 1,500 attempted orders and 34,560 isolated round trips. These are reruns of the existing authors’ tests. Their reference calculations do not constitute a separately implemented end-to-end simulator.
- `new_contracts.txt` and `probes.txt` capture the new review tests on that identical snapshot.
- `planted_defects.txt` shows the tuple (tests run, assertion failures, errors) for each original change. The original runners were not executed. Their literal changes are in `changes_tested.json`. To reproduce, start from clean code for every case. In the first group, replace the first specified fragment in replay with its replacement, then run the named test method. In the second, replace the unique fragment in the statistical helper and run all five of its tests. Nineteen changes produced assertion failures. Removing the schedule guard produced a KeyError. All twenty were detected. Inspect the reasons individually.
- The local review used Linux and CPython 3.13.5. Reviewed Python sources were loaded as text, then executed in memory under an OS syscall filter denying additional file opens, network access, new processes and program execution. Logging occurred outside this process. The JavaScript was inspected statically. Its continuous formula was recomputed separately. Mac isolation and current files have not been verified.
- `search_placebo.txt` is from a separate synthetic run using CPython 3.12.16, NumPy 2.3.5 and PCG64. A repeat produced identical output. It uses generated Gaussian returns with shared, persistent daily volatility. Each arm pays the same flat 24 bp round trip. That cost cancels in the paired score and remains in absolute P&L. The slot search is a demonstration of selection under a known null, distinct from QuantLab’s fixed all-slot QH rule. The calibration, search and fresh samples are independent. The 5% cutoff is calibrated by simulation and will vary across seeds.

All rates in this kit refer to simulated histories. A strategy with positive relative performance can still lose money. None of the logs qualifies a live system.
