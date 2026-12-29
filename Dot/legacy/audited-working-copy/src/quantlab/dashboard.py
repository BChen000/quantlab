from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any

from . import __version__
from .accounting import conclusion, idea_report, latest_runs, near_copies, overlap_notes
from .canon import to_plain, utc_now
from .db import connect, integrity_problems
from .paths import Paths
from .planning import latest_plan
from .prospective import progress
from .reviews import list_findings, runs_waiting_for_review
from .reporting import evidence_summary, net_performance
from .report import freshness_lines
from .sync import Busy, single_writer, sync

REPORT_PATH = re.compile(r"^/reports/(R-\d{4,})/(report\.html|report\.json|report\.md|series\.csv|decisions\.csv|orders\.csv)$")
TYPES = {"html": "text/html", "json": "application/json", "md": "text/plain", "csv": "text/csv"}
SECURITY = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
        "connect-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
SHOWN = ("cagr", "sharpe", "max_drawdown", "average_exposure", "cost_drag_per_year")


def _metrics(con: sqlite3.Connection, run_id: str) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for row in con.execute(
        "SELECT portfolio, metric, value FROM results WHERE run_id = ? AND portfolio IN "
        "('strategy', 'buy_and_hold')",
        (run_id,),
    ):
        if row["metric"] in SHOWN:
            out.setdefault(row["portfolio"], {})[row["metric"]] = row["value"]
    return out


def _attention(state: dict[str, Any]) -> list[dict[str, str]]:
    items = [
        {"text": f"History check failed: {p}.", "command": "quantlab verify"} for p in state["integrity"]
    ]
    for idea in state["ideas"]:
        if "suspicious_text" in idea["flags"]:
            items.append(
                {
                    "text": f"{idea['id']} has text that looks aimed at an AI. Read it, then clear it if it is harmless.",
                    "command": f"quantlab ideas {idea['id']}",
                }
            )
    counts = state["accounting"]["counts"]
    if counts["unreadable"]:
        items.append(
            {
                "text": f"Ideas from Dot that did not match the format: {counts['unreadable']}. Paste the newest file from the outbox folder into Dot.",
                "command": "open outbox",
            }
        )
    if counts["declared_but_missing"]:
        items.append(
            {
                "text": f"Ideas Dot says it has but never sent: {counts['declared_but_missing']}. Ask it to send them.",
                "command": "",
            }
        )
    plan = state["plan"]
    open_ideas = [i for i in state["ideas"] if i["status"] in ("needs_formulation", "blocked", "registered")]
    unplanned = [i for i in open_ideas if plan is None or i["id"] in plan["unplanned"]]
    if unplanned:
        items.append(
            {
                "text": f"Ideas not in a frozen test plan: {len(unplanned)}. Decide what to test before looking at results.",
                "command": "quantlab plan draft",
            }
        )
    for plan in state["prospective"]:
        if plan["phase"] == "ready to run":
            items.append(
                {"text": f"{plan['experiment']} has reached its end date.", "command": f"quantlab run {plan['experiment']}"}
            )
    for item in state["not_run"]:
        items.append({"text": f"{item['id']} is registered but not run: {item['name']}", "command": f"quantlab run {item['id']}"})
    for run in state["waiting_for_review"]:
        items.append({"text": f"{run['id']} is waiting for a Codex review: {run['name']}", "command": f"Ask Codex: Review run {run['id']}"})
    serious = [f for f in state["findings"] if f["decision"] == "open" and f["severity"] in ("blocker", "major")]
    for finding in serious:
        items.append({"text": f"{finding['id']} ({finding['severity']}) on {finding['run_id']} has no answer yet.", "command": "quantlab findings"})
    return items


def build_state(
    con: sqlite3.Connection, paths: Paths, now: datetime | None = None
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    accounting = idea_report(con)
    survivors = {r["best_run"]: r["survives"] for r in accounting["ideas"]}
    reviews: dict[str, list[dict[str, str]]] = {}
    for row in con.execute("SELECT run_id, reviewer, verdict, reproduced, created_at FROM reviews ORDER BY id"):
        reviews.setdefault(row["run_id"], []).append(dict(row))
    results = []
    for run in latest_runs(con):
        metrics = _metrics(con, run["id"])
        current = evidence_summary(con, run, accounting, as_of=now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        current["net_performance"] = net_performance(metrics, run["track"])
        report_path = paths.reports / run["id"] / "report.json"
        try:
            frozen = json.loads(report_path.read_text(encoding="utf-8"))
            inference = frozen["result"]["inference"]
            current["statistics"]["primary_periods"] = inference["primary_test"].get("periods_used")
            current["statistics"]["benchmark"] = inference.get("primary_benchmark", current["statistics"]["benchmark"])
            current["freshness"] = freshness_lines(frozen)
        except (OSError, ValueError, KeyError):
            pass
        results.append(
            {
                **{k: run[k] for k in ("id", "experiment_id", "hypothesis_id", "name", "stage", "track", "track_reason", "evidence_grade", "grade_reason", "verdict", "p_value", "finished_at")},
                "conclusion": conclusion(run["track"], run["stage"], run["evidence_grade"], run["verdict"], survivors.get(run["id"], False), run["cagr"], run["about_events"]),
                "metrics": metrics,
                "reporting": current,
                "reviews": reviews.get(run["id"], []),
                "report": f"reports/{run['id']}/report.html",
            }
        )
    plans = progress(con, paths, now)
    prospective_ids = {p["experiment"] for p in plans}
    state: dict[str, Any] = {
        "version": __version__,
        "generated_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "integrity": integrity_problems(con),
        "accounting": accounting,
        "results": results,
        "overlaps": overlap_notes(near_copies(con, paths)),
        "older_runs": con.execute("SELECT COUNT(*) FROM runs").fetchone()[0] - len(results),
        "prospective": plans,
        "plan": latest_plan(con),
        "not_run": [
            dict(r)
            for r in con.execute(
                "SELECT e.id, e.name FROM experiments e WHERE NOT EXISTS "
                "(SELECT 1 FROM runs r WHERE r.experiment_id = e.id AND r.status = 'completed') ORDER BY e.id"
            )
            if r["id"] not in prospective_ids
        ],
        "waiting_for_review": runs_waiting_for_review(con),
        "findings": list_findings(con),
        "reviews": [r for group in reviews.values() for r in group],
        "ideas": [
            {**dict(r), "flags": json.loads(r["flags"])}
            for r in con.execute(
                "SELECT id, submitted_by, external_id, title, family, status, status_reason, "
                "flags_json AS flags FROM hypotheses ORDER BY id"
            )
        ],
        "activity": [
            dict(r) for r in con.execute("SELECT at, kind, ref FROM events ORDER BY seq DESC LIMIT 25")
        ],
    }
    answers = {r["hypothesis"]: f"{r['conclusion']} ({r['best_run']})" for r in accounting["ideas"]}
    for item in state["ideas"]:
        if item["status"] == "tested":
            item["status_reason"] = answers.get(item["id"], "Reference history only")
    state["attention"] = _attention(state)
    return to_plain(state)


def page(state: dict[str, Any] | None) -> str:
    text = json.dumps(state, ensure_ascii=False, allow_nan=False)
    safe = text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    template = resources.files("quantlab").joinpath("templates", "dashboard.html").read_text("utf-8")
    return template.replace("__STATE__", safe)


class Handler(BaseHTTPRequestHandler):
    paths: Paths
    protocol_version = "HTTP/1.1"

    def _send(self, status: HTTPStatus, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in SECURITY.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _local(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self) -> None:
        if not self._local():
            self._send(HTTPStatus.FORBIDDEN, b"This page is only for this computer.", "text/plain")
            return
        target = self.path.split("?", 1)[0]
        if target == "/":
            self._send(HTTPStatus.OK, page(None).encode(), "text/html")
        elif target == "/api/state":
            con = connect(self.paths.db)
            try:
                state = build_state(con, self.paths)
            finally:
                con.close()
            state["sync"] = getattr(self.server, "last_sync", None)
            self._send(HTTPStatus.OK, json.dumps(state).encode(), "application/json")
        elif match := REPORT_PATH.match(target):
            wanted = self.paths.reports / match[1] / match[2]
            if wanted.is_file():
                self._send(HTTPStatus.OK, wanted.read_bytes(), TYPES[wanted.suffix[1:]])
            else:
                self._send(HTTPStatus.NOT_FOUND, b"No such report.", "text/plain")
        else:
            self._send(HTTPStatus.NOT_FOUND, b"Not found.", "text/plain")

    def log_message(self, *args: Any) -> None:
        return


def _worker(server: ThreadingHTTPServer, paths: Paths, stop: threading.Event, network: bool) -> None:
    next_network = 0.0
    while not stop.is_set():
        try:
            with single_writer(paths, wait=False):
                con = connect(paths.db)
                try:
                    online = network and time.time() >= next_network
                    done = sync(con, paths, network=online, only_settled=True)
                    if online:
                        next_network = time.time() + 1800
                finally:
                    con.close()
            server.last_sync = {"at": utc_now(), "problem": done["problem"]}
        except Busy:
            pass
        except Exception as error:
            server.last_sync = {"at": utc_now(), "problem": f"{type(error).__name__}: {error}"}
        stop.wait(5)


def serve(paths: Paths, port: int = 8765, network: bool = True) -> tuple[ThreadingHTTPServer, threading.Event]:
    handler = type("LocalHandler", (Handler,), {"paths": paths})
    problem: OSError | None = None
    for candidate in range(port, port + 20) if port else (0,):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), handler)
            break
        except OSError as error:
            problem = error
    else:
        raise RuntimeError(f"No free port from {port} to {port + 19}: {problem}")
    server.daemon_threads = True
    server.last_sync = None
    stop = threading.Event()
    threading.Thread(target=_worker, args=(server, paths, stop, network), daemon=True).start()
    return server, stop
