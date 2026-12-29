from __future__ import annotations

import fcntl
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator

from .data.providers import DataError
from .db import export_ledger
from .intake import ingest_inbox
from .paths import Paths
from .prospective import record_decisions
from .reviews import ingest_reviews


class Busy(RuntimeError):
    pass


@contextmanager
def single_writer(paths: Paths, wait: bool = True) -> Iterator[None]:
    with paths.lock.open("a+") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError as error:
            raise Busy("Another QuantLab command is running.") from error
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def sync(
    con: sqlite3.Connection,
    paths: Paths,
    network: bool = True,
    only_settled: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    from .audit_safety import sealed
    ideas = [] if sealed(paths) else ingest_inbox(con, paths, only_settled)
    reviews = ingest_reviews(con, paths, only_settled)
    decisions: list[dict[str, Any]] = []
    problem = None
    if network and not sealed(paths):
        try:
            decisions = record_decisions(con, paths, now)
        except DataError as error:
            con.rollback()
            problem = str(error)
    if ideas or reviews or decisions:
        export_ledger(con, paths.ledger)
    return {"ideas": ideas, "reviews": reviews, "decisions": decisions, "problem": problem}
