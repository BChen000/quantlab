"""Append-only pytest audit events; no project data access."""
from __future__ import annotations

import json
import os
from pathlib import Path


def _emit(event):
    target = Path(os.environ["QUANTLAB_PYTEST_EVENTS"])
    with target.open("a", encoding="utf-8") as out:
        out.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")
        out.flush()
        os.fsync(out.fileno())


def pytest_collection_finish(session):
    _emit({"type": "collection", "ids": [item.nodeid for item in session.items]})


def pytest_runtest_logreport(report):
    _emit({"type": "phase", "id": report.nodeid, "phase": report.when,
           "outcome": report.outcome, "xfail": getattr(report, "wasxfail", None),
           "reason": str(report.longrepr)[:1000] if report.skipped else None})


def pytest_sessionfinish(session, exitstatus):
    _emit({"type": "finish", "exit": int(exitstatus)})
