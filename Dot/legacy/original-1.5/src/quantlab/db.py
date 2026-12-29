from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .canon import canonical_json, sha256_text, utc_now

SCHEMA_VERSION = 4

TABLES = (
    "sources",
    "hypotheses",
    "hypothesis_sources",
    "formulations",
    "datasets",
    "experiments",
    "runs",
    "results",
    "trials",
    "window_openings",
    "reviews",
    "downloads",
    "intake_batches",
    "intake_rejections",
    "clearances",
    "experiment_data",
    "prospective_decisions",
    "run_labels",
    "audits",
    "findings",
    "finding_responses",
    "run_tests",
    "trial_windows",
    "test_plans",
    "test_plan_items",
    "run_flags",
    "events",
)

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE sources (
  id INTEGER PRIMARY KEY,
  url TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  author TEXT,
  published_at TEXT,
  accessed_at TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE hypotheses (
  id TEXT PRIMARY KEY,
  submitted_by TEXT NOT NULL,
  external_id TEXT NOT NULL,
  title TEXT NOT NULL,
  claim TEXT NOT NULL,
  family TEXT NOT NULL,
  universe_kind TEXT NOT NULL,
  first_public_date TEXT,
  status TEXT NOT NULL,
  status_reason TEXT,
  duplicate_of TEXT REFERENCES hypotheses(id),
  flags_json TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (submitted_by, external_id)
);

CREATE TABLE hypothesis_sources (
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
  source_id INTEGER NOT NULL REFERENCES sources(id),
  locator TEXT,
  summary TEXT,
  PRIMARY KEY (hypothesis_id, source_id)
);

CREATE TABLE formulations (
  id INTEGER PRIMARY KEY,
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
  version INTEGER NOT NULL,
  definition TEXT NOT NULL,
  parameters_json TEXT NOT NULL,
  strategy_key TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (hypothesis_id, version)
);

CREATE TABLE datasets (
  sha256 TEXT PRIMARY KEY,
  provider TEXT NOT NULL,
  symbol TEXT NOT NULL,
  kind TEXT NOT NULL,
  first_date TEXT NOT NULL,
  last_date TEXT NOT NULL,
  rows INTEGER NOT NULL,
  source_url TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,
  quality_json TEXT NOT NULL,
  meta_json TEXT NOT NULL,
  fetched_at TEXT NOT NULL
);

CREATE TABLE experiments (
  id TEXT PRIMARY KEY,
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
  name TEXT NOT NULL,
  stage TEXT NOT NULL CHECK (stage IN ('exploratory', 'confirmatory')),
  evidence_grade TEXT NOT NULL CHECK (evidence_grade IN ('A', 'B', 'C', 'D')),
  grade_reason TEXT NOT NULL,
  spec_json TEXT NOT NULL,
  spec_sha256 TEXT NOT NULL UNIQUE,
  git_commit TEXT,
  registered_at TEXT NOT NULL
);

CREATE TABLE runs (
  id TEXT PRIMARY KEY,
  experiment_id TEXT NOT NULL REFERENCES experiments(id),
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed')),
  verdict TEXT,
  environment_json TEXT NOT NULL,
  result_sha256 TEXT,
  error TEXT
);

CREATE TABLE results (
  run_id TEXT NOT NULL REFERENCES runs(id),
  portfolio TEXT NOT NULL,
  metric TEXT NOT NULL,
  value REAL,
  PRIMARY KEY (run_id, portfolio, metric)
);

CREATE TABLE trials (
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id),
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
  family TEXT NOT NULL,
  is_primary INTEGER NOT NULL,
  params_json TEXT NOT NULL,
  periods INTEGER NOT NULL,
  active_sharpe REAL,
  p_value REAL
);

CREATE TABLE window_openings (
  id INTEGER PRIMARY KEY,
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
  experiment_id TEXT NOT NULL REFERENCES experiments(id),
  market TEXT NOT NULL,
  first_date TEXT NOT NULL,
  last_date TEXT NOT NULL,
  opened_at TEXT NOT NULL
);

CREATE TABLE reviews (
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id),
  reviewer TEXT NOT NULL,
  verdict TEXT NOT NULL,
  reproduced INTEGER NOT NULL,
  payload_json TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);

CREATE TABLE events (
  seq INTEGER PRIMARY KEY,
  at TEXT NOT NULL,
  kind TEXT NOT NULL,
  ref TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  prev_sha256 TEXT NOT NULL,
  sha256 TEXT NOT NULL
);
"""

SCHEMA_2 = """
CREATE TABLE downloads (
  id INTEGER PRIMARY KEY,
  dataset_sha256 TEXT NOT NULL REFERENCES datasets(sha256),
  provider TEXT NOT NULL,
  symbol TEXT NOT NULL,
  source_url TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,
  meta_json TEXT NOT NULL,
  fetched_at TEXT NOT NULL
);

CREATE TABLE intake_batches (
  id INTEGER PRIMARY KEY,
  file_name TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  submitted_by TEXT NOT NULL,
  batch_id TEXT,
  total_collected INTEGER,
  received INTEGER NOT NULL,
  added INTEGER NOT NULL,
  unchanged INTEGER NOT NULL,
  rejected INTEGER NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE intake_rejections (
  id INTEGER PRIMARY KEY,
  batch INTEGER NOT NULL REFERENCES intake_batches(id),
  submitted_by TEXT NOT NULL,
  external_id TEXT NOT NULL,
  problem TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE clearances (
  id INTEGER PRIMARY KEY,
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
  reason TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE experiment_data (
  experiment_id TEXT PRIMARY KEY REFERENCES experiments(id),
  asset_sha256 TEXT NOT NULL REFERENCES datasets(sha256),
  cash_sha256 TEXT NOT NULL REFERENCES datasets(sha256),
  frozen_at TEXT NOT NULL
);

CREATE TABLE prospective_decisions (
  experiment_id TEXT NOT NULL REFERENCES experiments(id),
  decision_date TEXT NOT NULL,
  target REAL NOT NULL,
  data_sha256 TEXT NOT NULL REFERENCES datasets(sha256),
  recorded_at TEXT NOT NULL,
  deadline TEXT NOT NULL,
  on_time INTEGER NOT NULL,
  PRIMARY KEY (experiment_id, decision_date)
);

CREATE TABLE run_labels (
  run_id TEXT PRIMARY KEY REFERENCES runs(id),
  track TEXT NOT NULL CHECK (track IN ('executable', 'reference')),
  track_reason TEXT NOT NULL,
  evidence_grade TEXT NOT NULL CHECK (evidence_grade IN ('A', 'B', 'C', 'D')),
  grade_reason TEXT NOT NULL
);

CREATE TABLE audits (
  id INTEGER PRIMARY KEY,
  file_name TEXT NOT NULL,
  sha256 TEXT NOT NULL UNIQUE,
  contents_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE findings (
  id TEXT PRIMARY KEY,
  review_id INTEGER NOT NULL REFERENCES reviews(id),
  position INTEGER NOT NULL,
  severity TEXT NOT NULL,
  category TEXT NOT NULL,
  location TEXT,
  statement TEXT NOT NULL,
  evidence TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (review_id, position)
);

CREATE TABLE finding_responses (
  id INTEGER PRIMARY KEY,
  finding_id TEXT NOT NULL REFERENCES findings(id),
  decision TEXT NOT NULL CHECK (decision IN ('fixed', 'accepted', 'disputed', 'deferred')),
  response TEXT NOT NULL,
  git_commit TEXT,
  created_at TEXT NOT NULL
);
"""

SCHEMA_3 = """
CREATE TABLE run_tests (
  run_id TEXT NOT NULL REFERENCES runs(id),
  name TEXT NOT NULL,
  tail TEXT NOT NULL,
  estimate REAL NOT NULL,
  low REAL NOT NULL,
  high REAL NOT NULL,
  alpha REAL NOT NULL,
  p_two_sided REAL NOT NULL,
  p_greater REAL NOT NULL,
  p_less REAL NOT NULL,
  PRIMARY KEY (run_id, name)
);

CREATE TABLE trial_windows (
  trial_id INTEGER PRIMARY KEY REFERENCES trials(id),
  scope TEXT NOT NULL,
  first_decision TEXT NOT NULL
);

CREATE TABLE test_plans (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  alpha REAL NOT NULL,
  payload_json TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);

CREATE TABLE test_plan_items (
  plan_id TEXT NOT NULL REFERENCES test_plans(id),
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id),
  action TEXT NOT NULL CHECK (action IN ('test', 'skip', 'duplicate')),
  reason TEXT,
  overlaps_json TEXT NOT NULL,
  tested_before INTEGER NOT NULL,
  PRIMARY KEY (plan_id, hypothesis_id)
);
"""

SCHEMA_4 = """
CREATE TABLE run_flags (
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id),
  flag TEXT NOT NULL CHECK (flag IN ('capacity_unverified', 'withdrawn')),
  reason TEXT NOT NULL,
  finding_id TEXT REFERENCES findings(id),
  created_at TEXT NOT NULL,
  UNIQUE (run_id, flag)
);
"""

APPEND_ONLY_1 = (
    "sources",
    "hypothesis_sources",
    "formulations",
    "datasets",
    "experiments",
    "results",
    "trials",
    "window_openings",
    "reviews",
    "events",
)


APPEND_ONLY_2 = (
    "downloads",
    "intake_batches",
    "intake_rejections",
    "clearances",
    "experiment_data",
    "prospective_decisions",
    "run_labels",
    "audits",
    "findings",
    "finding_responses",
)

APPEND_ONLY_3 = ("run_tests", "trial_windows", "test_plans", "test_plan_items")
APPEND_ONLY_4 = ("run_flags",)

UNIQUE_KEYS_2 = {
    "sources": (("id",), ("url",)),
    "hypotheses": (("id",), ("submitted_by", "external_id")),
    "hypothesis_sources": (("hypothesis_id", "source_id"),),
    "formulations": (("id",), ("hypothesis_id", "version")),
    "datasets": (("sha256",),),
    "experiments": (("id",), ("spec_sha256",)),
    "runs": (("id",),),
    "results": (("run_id", "portfolio", "metric"),),
    "trials": (("id",),),
    "window_openings": (("id",),),
    "reviews": (("id",), ("payload_sha256",)),
    "events": (("seq",),),
    "downloads": (("id",),),
    "intake_batches": (("id",),),
    "intake_rejections": (("id",),),
    "clearances": (("id",),),
    "experiment_data": (("experiment_id",),),
    "prospective_decisions": (("experiment_id", "decision_date"),),
    "run_labels": (("run_id",),),
    "audits": (("id",), ("sha256",)),
    "findings": (("id",), ("review_id", "position")),
    "finding_responses": (("id",),),
}

UNIQUE_KEYS_3 = {
    "run_tests": (("run_id", "name"),),
    "trial_windows": (("trial_id",),),
    "test_plans": (("id",), ("payload_sha256",)),
    "test_plan_items": (("plan_id", "hypothesis_id"),),
}

UNIQUE_KEYS_4 = {"run_flags": (("id",), ("run_id", "flag"))}

UNIQUE_KEYS = {**UNIQUE_KEYS_2, **UNIQUE_KEYS_3, **UNIQUE_KEYS_4}


def _append_only(tables: Iterable[str]) -> str:
    return "\n".join(
        f"CREATE TRIGGER {table}_no_{action.lower()} BEFORE {action} ON {table} "
        f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END;"
        for table in tables
        for action in ("UPDATE", "DELETE")
    )


def _no_replace(unique_keys: dict[str, tuple[tuple[str, ...], ...]]) -> str:
    return "\n".join(
        f"CREATE TRIGGER {table}_no_replace_{number} BEFORE INSERT ON {table} WHEN EXISTS "
        f"(SELECT 1 FROM {table} WHERE {' AND '.join(f'{c} = NEW.{c}' for c in key)}) "
        f"BEGIN SELECT RAISE(ABORT, '{table} already has this row'); END;"
        for table, keys in unique_keys.items()
        for number, key in enumerate(keys)
    )


SPECIAL_TRIGGERS = """
CREATE TRIGGER hypotheses_no_delete BEFORE DELETE ON hypotheses
BEGIN SELECT RAISE(ABORT, 'hypotheses is append-only'); END;
CREATE TRIGGER hypotheses_payload_frozen BEFORE UPDATE ON hypotheses
WHEN OLD.payload_sha256 IS NOT NEW.payload_sha256 OR OLD.id IS NOT NEW.id
BEGIN SELECT RAISE(ABORT, 'a submitted hypothesis cannot be rewritten'); END;
CREATE TRIGGER runs_no_delete BEFORE DELETE ON runs
BEGIN SELECT RAISE(ABORT, 'runs is append-only'); END;
CREATE TRIGGER runs_final BEFORE UPDATE ON runs WHEN OLD.status <> 'running'
BEGIN SELECT RAISE(ABORT, 'a finished run cannot be changed'); END;
"""

FROZEN_TRIGGER = """
DROP TRIGGER hypotheses_payload_frozen;
CREATE TRIGGER hypotheses_payload_frozen BEFORE UPDATE ON hypotheses
WHEN OLD.payload_sha256 IS NOT NEW.payload_sha256 OR OLD.payload_json IS NOT NEW.payload_json
  OR OLD.id IS NOT NEW.id OR OLD.submitted_by IS NOT NEW.submitted_by
  OR OLD.external_id IS NOT NEW.external_id OR OLD.family IS NOT NEW.family
  OR OLD.first_public_date IS NOT NEW.first_public_date OR OLD.created_at IS NOT NEW.created_at
BEGIN SELECT RAISE(ABORT, 'a submitted hypothesis cannot be rewritten'); END;
"""


def _run_script(con: sqlite3.Connection, *scripts: str) -> None:
    statement = ""
    for line in "\n".join(scripts).splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            con.execute(statement)
            statement = ""
    if statement.strip():
        raise RuntimeError("Unfinished SQL in the schema.")


def _create_version_1(con: sqlite3.Connection) -> None:
    _run_script(con, SCHEMA, _append_only(APPEND_ONLY_1), SPECIAL_TRIGGERS)
    con.execute("INSERT INTO meta VALUES ('schema_version', '1')")


def _upgrade_to_2(con: sqlite3.Connection) -> None:
    _run_script(con, SCHEMA_2, _append_only(APPEND_ONLY_2), _no_replace(UNIQUE_KEYS_2), FROZEN_TRIGGER)
    con.execute(
        "INSERT INTO downloads (dataset_sha256, provider, symbol, source_url, raw_sha256, meta_json, "
        "fetched_at) SELECT sha256, provider, symbol, source_url, raw_sha256, meta_json, fetched_at "
        "FROM datasets ORDER BY rowid"
    )
    con.execute("UPDATE meta SET value = '2' WHERE key = 'schema_version'")


def _upgrade_to_3(con: sqlite3.Connection) -> None:
    _run_script(con, SCHEMA_3, _append_only(APPEND_ONLY_3), _no_replace(UNIQUE_KEYS_3))
    con.execute("UPDATE meta SET value = '3' WHERE key = 'schema_version'")


def _upgrade_to_4(con: sqlite3.Connection) -> None:
    _run_script(con, SCHEMA_4, _append_only(APPEND_ONLY_4), _no_replace(UNIQUE_KEYS_4))
    con.execute("UPDATE meta SET value = '4' WHERE key = 'schema_version'")


UPGRADES = {1: _upgrade_to_2, 2: _upgrade_to_3, 3: _upgrade_to_4}


def _version(con: sqlite3.Connection) -> int:
    row = con.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return int(row["value"]) if row else 0


def _back_up(con: sqlite3.Connection, path: Path, version: int) -> Path:
    folder = path.parent / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"{path.stem}-schema{version}-{utc_now().replace(':', '').replace('-', '')}.db"
    copy = sqlite3.connect(target)
    with copy:
        con.backup(copy)
    copy.close()
    return target


def connect(path: Path) -> sqlite3.Connection:
    fresh = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    if fresh:
        with con:
            con.execute("BEGIN IMMEDIATE")
            _create_version_1(con)
            for upgrade in UPGRADES.values():
                upgrade(con)
        return con
    version = _version(con)
    if version in UPGRADES:
        _back_up(con, path, version)
        with con:
            con.execute("BEGIN IMMEDIATE")
            while (current := _version(con)) in UPGRADES:
                UPGRADES[current](con)
                log_event(con, "schema_upgraded", "database", {"from": current, "to": current + 1})
        version = _version(con)
    if version != SCHEMA_VERSION:
        raise RuntimeError("Database schema version does not match this code.")
    return con


def next_id(con: sqlite3.Connection, table: str, prefix: str) -> str:
    row = con.execute(
        f"SELECT MAX(CAST(SUBSTR(id, {len(prefix) + 2}) AS INTEGER)) AS top FROM {table}"
    ).fetchone()
    return f"{prefix}-{(row['top'] or 0) + 1:04d}"


def log_event(con: sqlite3.Connection, kind: str, ref: str, payload: Any) -> None:
    last = con.execute("SELECT seq, sha256 FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    seq = (last["seq"] if last else 0) + 1
    prev = last["sha256"] if last else "0" * 64
    at = utc_now()
    body = canonical_json(payload)
    digest = sha256_text("\n".join((str(seq), at, kind, ref, body, prev)))
    con.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)", (seq, at, kind, ref, body, prev, digest)
    )


def verify_event_chain(con: sqlite3.Connection) -> bool:
    prev = "0" * 64
    for expected, row in enumerate(con.execute("SELECT * FROM events ORDER BY seq"), start=1):
        digest = sha256_text(
            "\n".join(
                (str(row["seq"]), row["at"], row["kind"], row["ref"], row["payload_json"], prev)
            )
        )
        if row["seq"] != expected or row["prev_sha256"] != prev or row["sha256"] != digest:
            return False
        prev = digest
    return True


def rows(con: sqlite3.Connection, sql: str, args: Iterable[Any] = ()) -> list[dict[str, Any]]:
    return [dict(r) for r in con.execute(sql, tuple(args))]


def export_ledger(con: sqlite3.Connection, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for table in TABLES:
        target = folder / f"{table}.jsonl"
        lines = [canonical_json(r) for r in rows(con, f"SELECT * FROM {table} ORDER BY rowid")]
        target.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        written.append(target)
    return written


def restore_ledger(folder: Path, path: Path) -> sqlite3.Connection:
    if path.exists():
        raise FileExistsError(f"{path} already exists; move it away before restoring.")
    con = connect(path)
    for table in TABLES:
        source = folder / f"{table}.jsonl"
        if not source.exists():
            continue
        for line in source.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            columns = ", ".join(record)
            marks = ", ".join("?" for _ in record)
            con.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(record.values()))
    con.commit()
    if not verify_event_chain(con):
        raise RuntimeError("The restored event log fails its hash check.")
    return con


def integrity_problems(con: sqlite3.Connection) -> list[str]:
    problems = []
    if not verify_event_chain(con):
        problems.append("the event log fails its hash check")
    logged = {
        (e["kind"], e["ref"]): json.loads(e["payload_json"])
        for e in con.execute("SELECT kind, ref, payload_json FROM events")
    }
    for row in con.execute("SELECT id, payload_json, payload_sha256 FROM hypotheses"):
        entry = logged.get(("hypothesis_added", row["id"]), {})
        if sha256_text(row["payload_json"]) != row["payload_sha256"] or entry.get("sha256") != row["payload_sha256"]:
            problems.append(f"{row['id']} does not match its hash")
    for row in con.execute("SELECT id, spec_json, spec_sha256 FROM experiments"):
        entry = logged.get(("experiment_registered", row["id"]), {})
        if sha256_text(row["spec_json"]) != row["spec_sha256"] or entry.get("spec_sha256") != row["spec_sha256"]:
            problems.append(f"{row['id']} does not match its hash")
    for row in con.execute("SELECT id, result_sha256 FROM runs WHERE status = 'completed'"):
        entry = logged.get(("run_completed", row["id"]), {})
        if entry.get("result_sha256") != row["result_sha256"]:
            problems.append(f"{row['id']} does not match its log entry")
    for row in con.execute("SELECT id, payload_json, payload_sha256 FROM test_plans"):
        entry = logged.get(("plan_frozen", row["id"]), {})
        if sha256_text(row["payload_json"]) != row["payload_sha256"] or entry.get("sha256") != row["payload_sha256"]:
            problems.append(f"{row['id']} does not match its hash")
    return problems
