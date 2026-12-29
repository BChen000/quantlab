from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

from .canon import utc_now
from .db import connect, export_ledger, integrity_problems
from .intake import IntakeError, read_untrusted_json
from .paths import Paths
from .reviews import import_archive, import_review, respond_from_file


class HistoryError(RuntimeError):
    pass


def _copy_missing(source: Path, target: Path) -> int:
    count = 0
    if not source.is_dir():
        return 0
    for item in source.rglob("*"):
        if item.is_symlink() or not item.is_file():
            continue
        place = target / item.relative_to(source)
        if not place.exists():
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, place)
            count += 1
    return count


def _first_event(con: sqlite3.Connection) -> str | None:
    row = con.execute("SELECT sha256 FROM events WHERE seq = 1").fetchone()
    return row["sha256"] if row else None


def _is_earlier_copy(old_events: list[tuple[int, str]], current: sqlite3.Connection) -> bool:
    ours = {r["seq"]: r["sha256"] for r in current.execute("SELECT seq, sha256 FROM events")}
    return bool(old_events) and all(ours.get(seq) == digest for seq, digest in old_events)


def _bring_back_reviews(con: sqlite3.Connection, paths: Paths) -> None:
    for item in sorted((paths.reviews / "accepted").iterdir()):
        try:
            if item.suffix == ".zip":
                import_archive(con, paths, item)
            elif item.suffix == ".json":
                import_review(con, item.read_bytes(), item.name)
        except IntakeError:
            con.rollback()
    answers = paths.audits / "responses.json"
    if answers.exists():
        respond_from_file(con, read_untrusted_json(answers), skip_missing=True)


def _run_ids(con: sqlite3.Connection) -> dict[str, str | None]:
    return {r["id"]: r["result_sha256"] for r in con.execute("SELECT id, result_sha256 FROM runs")}


def use_history(paths: Paths, old_folder: Path) -> dict[str, object]:
    old = Paths(old_folder.expanduser().resolve())
    if old.root == paths.root:
        raise HistoryError("That is this folder.")
    if not old.db.exists():
        raise HistoryError(f"There is no quantlab.db in {old.root}.")
    stamp = utc_now().replace(":", "").replace("-", "")
    trial = paths.root / f".incoming-{stamp}" / "quantlab.db"
    trial.parent.mkdir()
    try:
        source = sqlite3.connect(f"file:{old.db}?mode=ro", uri=True)
        copy = sqlite3.connect(trial)
        with copy:
            source.backup(copy)
        old_events = source.execute("SELECT seq, sha256 FROM events ORDER BY seq").fetchall()
        source.close()
        copy.close()
        incoming = connect(trial)
        problems = integrity_problems(incoming)
        if problems:
            raise HistoryError(f"The old history fails its checks: {'; '.join(problems)}.")
        set_aside: list[str] = []
        if paths.db.exists():
            current = connect(paths.db)
            same = _first_event(current) == _first_event(incoming)
            contained = same and _is_earlier_copy(old_events, current)
            theirs = _run_ids(incoming)
            set_aside = [i for i, digest in _run_ids(current).items() if theirs.get(i, "") != digest]
            current.close()
            if not same:
                raise HistoryError("The old folder holds a different lab, not an earlier copy of this one.")
            if contained:
                count = len(theirs)
                incoming.close()
                return {"runs": count, "files": 0, "previous": None, "set_aside": []}
        runs = [r["id"] for r in incoming.execute("SELECT id FROM runs WHERE status = 'completed'")]
        absent = [r for r in runs if not (old.reports / r / "report.json").exists()]
        if absent:
            raise HistoryError(f"The old folder is missing the report for {absent[0]}.")
        incoming.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        incoming.close()
        kept = paths.root / "backups" / f"replaced-{stamp}"
        kept.mkdir(parents=True)
        for name in ("quantlab.db", "quantlab.db-wal", "quantlab.db-shm", "reports", "ledger"):
            item = paths.root / name
            if item.exists():
                shutil.move(str(item), kept / name)
        shutil.move(str(trial), paths.db)
        shutil.copytree(old.reports, paths.reports)
        copied = sum(
            _copy_missing(old.root / part, paths.root / part)
            for part in ("data", "inbox", "reviews", "audits", "experiments", "outbox")
        )
    finally:
        shutil.rmtree(trial.parent, ignore_errors=True)
    con = connect(paths.db)
    paths.ensure()
    if (paths.reviews / "accepted").is_dir():
        _bring_back_reviews(con, paths)
    export_ledger(con, paths.ledger)
    con.close()
    return {"runs": len(runs), "files": copied, "previous": kept, "set_aside": set_aside}
