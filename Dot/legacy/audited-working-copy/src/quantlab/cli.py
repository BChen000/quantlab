from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path
from typing import Any

from . import __version__
from .accounting import flag_run, idea_report, near_copies, overlap_notes, run_label
from .canon import pretty_json, sha256_json
from .dashboard import build_state, page, serve
from .data.providers import DataError
from .data.store import dataset_row, fetch, load
from .db import connect, export_ledger, integrity_problems, restore_ledger, rows
from .experiment import (
    ExperimentError,
    environment,
    register,
    register_forward,
    reproduce,
    run,
)
from .history import HistoryError, use_history
from .intake import IntakeError, clear_flag, ingest_inbox, read_untrusted_json
from .paths import Paths, find_root
from .planning import draft_plan, freeze_plan_file, latest_plan
from .prospective import NotReady, progress
from .report import render
from .reviews import ingest_reviews, list_findings, respond, respond_from_file
from .sync import single_writer, sync

from .audit_safety import AuditSealError


KNOWN_ERRORS = (
    AuditSealError,
    DataError,
    ExperimentError,
    HistoryError,
    IntakeError,
    NotReady,
    FileExistsError,
    FileNotFoundError,
    KeyError,
    ValueError,
)


def show(records: list[dict[str, Any]], columns: list[tuple[str, str, int]]) -> None:
    if not records:
        print("Nothing here yet.")
        return
    cells = [[str(r.get(k) if r.get(k) is not None else "-")[:w] for k, _, w in columns] for r in records]
    widths = [max(len(t), *(len(c[i]) for c in cells)) for i, (_, t, _) in enumerate(columns)]
    print("  ".join(t.ljust(w) for (_, t, _), w in zip(columns, widths)).rstrip())
    for line in cells:
        print("  ".join(c.ljust(w) for c, w in zip(line, widths)).rstrip())


def print_ideas(outcomes: list[dict[str, Any]]) -> None:
    for item in outcomes:
        if not item["accepted"]:
            print(f"{item['file']}: rejected. {item['problem']}")
            continue
        print(
            f"{item['file']}: {len(item['added'])} added, {len(item['unchanged'])} already here, "
            f"{len(item['conflicts'])} conflicts, {len(item['rejected'])} not readable"
        )
        for entry in item["added"]:
            print(f"  {entry['id']}  {entry['external_id']}: {entry['status']}" + (f" ({entry['reason']})" if entry["reason"] else ""))
        for entry in item["conflicts"]:
            print(f"  {entry['id']}  {entry['external_id']}: already here with different content; send it under a new external_id")
        for entry in item["rejected"]:
            print(f"  {entry['external_id']}: {entry['problem']}")
        if "fix_request" in item:
            print(f"  Paste this file into Dot to get them fixed: {item['fix_request']}")


def print_reviews(outcomes: list[dict[str, Any]]) -> None:
    for item in outcomes:
        if not item["accepted"]:
            print(f"{item['file']}: not imported. {item['problem']}")
            continue
        state = f"{item['findings']} findings" if item["new"] else "already here"
        print(f"{item['file']}: {item['run']} {item['verdict']}, {state}")
        for change in item["changes"]:
            print(f"  {change}")


def command_status(con, paths, args) -> int:
    counts = {t: con.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"] for t in ("hypotheses", "experiments", "runs", "datasets", "reviews")}
    print(f"QuantLab {__version__} in {paths.root}")
    print(", ".join(f"{n} {t}" for t, n in counts.items()))
    problems = integrity_problems(con)
    print(f"History intact: {'yes' if not problems else 'NO, ' + '; '.join(problems)}")
    env = environment(paths)
    print(f"Python {env['python']}, {env['machine']}, code {env['code_sha256'][:12]}")
    return 0


def command_verify(con, paths, args) -> int:
    from .audit_safety import sealed
    if sealed(paths):
        problems = integrity_problems(con)
        counts = [((paths.snapshots / f"{r['sha256']}.parquet").exists()) for r in con.execute("SELECT sha256 FROM datasets")]
        print("Sealed audit: metadata only; no market values or report performance fields loaded.")
        print(f"Event chain and registry: {'valid' if not problems else 'INVALID'}; {sum(counts)}/{len(counts)} snapshot files present.")
        for problem in problems:
            print(f"PROBLEM: {problem}")
        return 1 if problems else 0
    problems = integrity_problems(con)
    for row in con.execute("SELECT id, result_sha256 FROM runs WHERE status = 'completed'").fetchall():
        target = paths.reports / row["id"] / "report.json"
        if not target.exists():
            problems.append(f"{row['id']} has no report.json")
        elif sha256_json(json.loads(target.read_text(encoding="utf-8"))["result"]) != row["result_sha256"]:
            problems.append(f"{row['id']} report.json was changed after the run")
    checked, absent = 0, 0
    for row in con.execute("SELECT sha256 FROM datasets").fetchall():
        if (paths.snapshots / f"{row['sha256']}.parquet").exists():
            checked += 1
            try:
                load(paths, row["sha256"])
            except DataError as error:
                problems.append(str(error))
        else:
            absent += 1
    for problem in problems:
        print(f"PROBLEM: {problem}")
    if not problems:
        print(f"Everything matches: event log, ideas, experiments, reports and {checked} data files.")
    if absent:
        print(f"{absent} data file{'s are' if absent != 1 else ' is'} not here. A run that needs one downloads it again and checks its hash.")
    return 1 if problems else 0


def command_ingest(con, paths, args) -> int:
    from .audit_safety import sealed
    if sealed(paths):
        raise ExperimentError("Sealed audit: research intake is paused. Review imports remain available.")
    outcomes = ingest_inbox(con, paths)
    if not outcomes:
        print(f"No idea files in {paths.inbox}")
    print_ideas(outcomes)
    return 0 if all(o["accepted"] and not o["rejected"] for o in outcomes) else 1


def command_sync(con, paths, args) -> int:
    done = sync(con, paths, network=not args.offline)
    print_ideas(done["ideas"])
    print_reviews(done["reviews"])
    for item in done["decisions"]:
        word = "stocks" if item["target"] > 0 else "cash"
        print(f"{item['experiment']} {item['date']}: decision recorded ({word}, {'on time' if item['on_time'] else 'late'})")
    if done["problem"]:
        print(f"Could not update prices: {done['problem']}")
    if not any((done["ideas"], done["reviews"], done["decisions"], done["problem"])):
        print("Nothing new.")
    return 0


def command_ideas(con, paths, args) -> int:
    if args.id:
        row = con.execute("SELECT * FROM hypotheses WHERE id = ?", (args.id,)).fetchone()
        if row is None:
            print(f"There is no hypothesis {args.id}.")
            return 1
        record = dict(row)
        record["payload"] = json.loads(record.pop("payload_json"))
        record["flags"] = json.loads(record.pop("flags_json"))
        print(pretty_json(record), end="")
        return 0
    show(
        rows(con, "SELECT id, family, status, title, status_reason FROM hypotheses ORDER BY id"),
        [("id", "ID", 8), ("family", "Family", 14), ("status", "Status", 18), ("title", "Title", 50), ("status_reason", "Why", 60)],
    )
    return 0


def command_clear(con, paths, args) -> int:
    done = clear_flag(con, args.id, args.reason)
    print(f"{done['id']} is now {done['status']}" + (f": {done['reason']}" if done["reason"] else ""))
    return 0


def command_data(con, paths, args) -> int:
    if args.provider:
        digest = fetch(con, paths, args.provider, args.symbol, refresh=args.refresh)
        item = dataset_row(con, digest, args.provider, args.symbol)
        print(f"{args.provider}:{args.symbol} {item['first_date']} to {item['last_date']}, {item['rows']} rows, {digest[:12]}")
        for warning in item["quality"].get("warnings", []):
            print(f"  note: {warning}")
        return 0
    show(
        rows(
            con,
            "SELECT w.provider, w.symbol, d.first_date, d.last_date, d.rows, SUBSTR(d.sha256, 1, 12) AS sha, "
            "MAX(w.fetched_at) AS fetched FROM downloads w JOIN datasets d ON d.sha256 = w.dataset_sha256 "
            "GROUP BY w.provider, w.symbol, d.sha256 ORDER BY MIN(w.id)",
        ),
        [("provider", "Provider", 14), ("symbol", "Symbol", 10), ("first_date", "First", 10), ("last_date", "Last", 10), ("rows", "Rows", 7), ("sha", "Hash", 12), ("fetched", "Downloaded", 20)],
    )
    return 0


def _registered(done: dict[str, Any]) -> None:
    word = "registered" if done["new"] else "was already registered"
    print(f"{done['id']} {word}. Evidence grade {done['grade']}: {done['reason']}.")
    label = "Executable" if done["track"] == "executable" else "Reference only"
    print(f"{label}: {done['track_reason']}.")


def command_register(con, paths, args) -> int:
    _registered(register(con, paths, read_untrusted_json(Path(args.spec))))
    return 0


def command_forward(con, paths, args) -> int:
    done, spec = register_forward(con, paths, read_untrusted_json(Path(args.spec)), args.months)
    target = paths.root / "experiments" / f"forward_{done['id']}.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(pretty_json(spec), encoding="utf-8")
    _registered(done)
    print(f"Window: {spec['window']['start']} to {spec['window']['end']}. Results stay hidden until it ends.")
    plan = next(p for p in progress(con, paths) if p["experiment"] == done["id"])
    if plan["smallest_detectable_sharpe_difference"]:
        print(
            f"Over {args.months} months this can only detect a Sharpe difference of about "
            f"{plan['smallest_detectable_sharpe_difference']:.2f} or more."
        )
    print("Keep the dashboard open, or run quantlab sync, on the evening of each month's last trading day.")
    return 0


def command_run(con, paths, args) -> int:
    run_id = run(con, paths, args.experiment)
    folder = paths.reports / run_id
    print((folder / "report.md").read_text(encoding="utf-8"))
    print(f"Open {folder / 'report.html'}")
    export_ledger(con, paths.ledger)
    return 0


def _short(value: Any) -> str:
    text = f"{value:.6g}" if isinstance(value, float) else json.dumps(value)
    return text if len(text) <= 60 else text[:57] + "..."


def _code_line(done: dict[str, Any]) -> str:
    if done["same_code"]:
        return "Code: the same as when it ran."
    commit = (done["git_commit"] or "unknown")[:7]
    files = done["changed_files"]
    if files is None:
        return f"Code: changed since it ran at commit {commit}. Git is not available here to list the files."
    if not files:
        return f"Code: changed since it ran at commit {commit}, outside src."
    first = ("analysis.py", "engine/", "stats/", "strategies/", "data/", "experiment.py")
    ranked = sorted(files, key=lambda f: (not f.startswith(first), f))
    more = f" and {len(ranked) - 6} more" if len(ranked) > 6 else ""
    return f"Code: changed since it ran at commit {commit}: {', '.join(ranked[:6])}{more}."


def _original_line(done: dict[str, Any]) -> str | None:
    original = done["original_code"]
    if original is None:
        return None
    if not original["done"]:
        return f"Original code: not replayed, because {original['reason']}."
    word = "matches bit for bit" if original["identical"] else "does NOT match"
    return f"Original code: replayed from Git, and the stored result {word}."


def command_reproduce(con, paths, args) -> int:
    done = reproduce(con, paths, args.run_id, with_original_code=not args.current_only)
    if args.json:
        Path(args.json).write_text(pretty_json(done), encoding="utf-8")
    if done["fill_rules_replaced"]:
        print(f"{args.run_id} used fill rules that the current code replaced, so only its original code can repeat it.")
    elif done["identical"]:
        print(f"{args.run_id} reproduced bit for bit with the current code.")
    elif done["matches"] and not done["corrected"]:
        print(f"{args.run_id} reproduced. Every number is within {done['tolerance']:.0e}.")
    elif done["matches"]:
        print(f"{args.run_id} reproduced, except for {len(done['corrected'])} values changed by documented corrections:")
    else:
        print(f"{args.run_id} did NOT reproduce. {len(done['unexplained'])} values differ:")
    listed = done["unexplained"] or done["corrected"]
    for item in listed[: args.show]:
        print(f"  {item['path']}: {_short(item['old'])} -> {_short(item['new'])}" + (f" ({item['why']})" if item["why"] else ""))
    if listed and len(listed) > args.show:
        print(f"  ... and {len(listed) - args.show} more (use --show or --json)")
    print(_code_line(done))
    original = _original_line(done)
    if original:
        print(original)
    failed = done["original_code"] and done["original_code"]["done"] and not done["original_code"]["identical"]
    return 0 if done["matches"] and not failed else 1


def command_render(con, paths, args) -> int:
    folder = paths.reports / args.run_id
    render(folder)
    print(f"Rebuilt {folder / 'report.html'}")
    return 0


def command_runs(con, paths, args) -> int:
    records = rows(
        con,
        "SELECT r.id, r.experiment_id, e.name, r.status, r.verdict, "
        "(SELECT GROUP_CONCAT(v.reviewer || ':' || v.verdict, ', ') FROM reviews v WHERE v.run_id = r.id) AS reviews "
        "FROM runs r JOIN experiments e ON e.id = r.experiment_id ORDER BY r.rowid",
    )
    for record in records:
        if record["status"] == "completed":
            label = run_label(con, record["id"])
            record.update({"track": label["track"], "grade": label["evidence_grade"]})
    show(
        records,
        [("id", "Run", 8), ("experiment_id", "Experiment", 10), ("name", "Name", 52), ("track", "Track", 10), ("grade", "Grade", 5), ("status", "Status", 10), ("verdict", "Verdict", 13), ("reviews", "Reviews", 40)],
    )
    return 0


def command_forward_status(con, paths, args) -> int:
    records = progress(con, paths)
    for record in records:
        record["months"] = f"{record['months_done']} of {record['months_total']}"
    show(
        records,
        [("experiment", "Experiment", 10), ("phase", "Phase", 16), ("start", "Start", 10), ("end", "End", 10), ("months", "Months", 10), ("recorded", "Recorded", 8), ("late", "Late", 5), ("run", "Run", 8)],
    )
    return 0


def command_multiplicity(con, paths, args) -> int:
    report = idea_report(con, args.alpha)
    counts = report["counts"]
    print(
        f"Ideas corrected for: {report['ideas_corrected_for']} ({counts['received']} received, "
        f"{counts['duplicates']} duplicates, {counts['unreadable']} unreadable, "
        f"{counts['declared_but_missing']} declared but missing)."
    )
    print(
        f"{report['tested_ideas']} tested, {report['distinct_rules']} different rules tried, "
        f"{report['rule_and_market_combinations']} rule and market combinations, {report['failed_runs']} failed runs."
    )
    for item in report["ideas"]:
        for key in ("p_value", "bh", "by", "holm"):
            item[key] = f"{item[key]:.4f}"
    show(report["ideas"], [("hypothesis", "Idea", 8), ("title", "Title", 44), ("stage", "Stage", 12), ("tests", "Tests", 5), ("p_value", "p", 7), ("bh", "BH", 7), ("by", "BY", 7), ("holm", "Holm", 7), ("evidence_grade", "Grade", 5), ("conclusion", "Conclusion", 90)])
    print("The correction only looks for rules that do better. A rule that did worse gets p = 1 here, even if its own test is clear.")
    if report["reference_runs"]:
        names = ", ".join(r["id"] for r in report["reference_runs"])
        print(f"Not counted, because nobody could have traded them as shown: {names}")
    for note in overlap_notes(near_copies(con, paths)):
        print(note)
    return 0


def command_review(con, paths, args) -> int:
    outcomes = ingest_reviews(con, paths)
    if not outcomes:
        print(f"No .json or .zip files in {paths.reviews}")
    print_reviews(outcomes)
    return 0 if all(i["accepted"] for i in outcomes) else 1


def command_findings(con, paths, args) -> int:
    records = list_findings(con)
    if args.id:
        records = [r for r in records if r["id"] == args.id]
        print(pretty_json(records[0]) if records else f"There is no finding {args.id}.")
        return 0 if records else 1
    show(records, [("id", "ID", 7), ("run_id", "Run", 7), ("severity", "Severity", 8), ("category", "Category", 15), ("decision", "Answer", 9), ("statement", "Finding", 90)])
    return 0


def command_respond(con, paths, args) -> int:
    if args.file:
        added = respond_from_file(con, read_untrusted_json(Path(args.file)))
        print(f"{added} answers added")
        return 0
    if not (args.id and args.decision and args.response):
        raise ValueError("Give a finding, a decision and an explanation, or --file.")
    respond(con, args.id, args.decision, args.response, args.commit)
    print(f"{args.id}: {args.decision}")
    return 0


def command_plan(con, paths, args) -> int:
    if args.action == "draft":
        target = Path(args.file or paths.root / "experiments" / "test_plan.json")
        if target.exists():
            raise FileExistsError(f"{target} already exists. Move it, or give another name with --file.")
        plan = draft_plan(con, args.name, args.alpha)
        target.write_text(pretty_json(plan), encoding="utf-8")
        counts = {a: sum(i["action"] == a for i in plan["ideas"]) for a in ("test", "skip", "duplicate")}
        print(f"Wrote {target}: {counts['test']} to test, {counts['skip']} skipped, {counts['duplicate']} duplicates.")
        print("Edit it, then run quantlab plan freeze.")
        return 0
    if args.action == "freeze":
        done = freeze_plan_file(con, read_untrusted_json(Path(args.file or paths.root / "experiments" / "test_plan.json")))
        print(f"{done['id']} {'frozen' if done['new'] else 'was already frozen'}.")
        return 0
    plan = latest_plan(con)
    if plan is None:
        print("There is no frozen test plan yet.")
        return 0
    print(f"{plan['id']} {plan['name']}, frozen {plan['created_at']}, alpha {plan['alpha']}")
    records = [{**i, "overlaps": ", ".join(json.loads(i["overlaps_json"]))} for i in plan["items"].values()]
    show(records, [("hypothesis_id", "Idea", 8), ("action", "Action", 9), ("reason", "Reason", 60), ("overlaps", "Overlaps", 40)])
    if plan["unplanned"]:
        print(f"Not in this plan: {', '.join(plan['unplanned'])}")
    return 0


def command_export(con, paths, args) -> int:
    written = export_ledger(con, paths.ledger)
    print(f"Wrote {len(written)} files to {paths.ledger}")
    return 0


def command_flag(con, paths, args) -> int:
    flag_run(con, args.run_id, args.flag, args.reason, args.finding)
    print(f"{args.run_id} no longer counts as tradable. Its report and numbers are unchanged.")
    return 0


def command_dashboard(paths, args) -> int:
    if args.save:
        con = connect(paths.db)
        Path(args.save).write_text(page(build_state(con, paths)), encoding="utf-8")
        con.close()
        print(f"Saved {args.save}")
        return 0
    connect(paths.db).close()
    from .audit_safety import sealed
    server, stop = serve(paths, args.port, network=not args.offline and not sealed(paths))
    address = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Dashboard: {address}\nIt imports new files from inbox and reviews every few seconds.\nPress Control-C to stop.", flush=True)
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        stop.set()
        server.server_close()
    return 0


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="quantlab", description="Local quantitative trading research")
    sub = top.add_subparsers(dest="command", required=True)

    def add(name: str, text: str, handler=None, writes: bool = True) -> argparse.ArgumentParser:
        entry = sub.add_parser(name, help=text)
        entry.set_defaults(handler=handler, writes=writes)
        return entry

    dash = add("dashboard", "open the dashboard in your browser")
    dash.add_argument("--port", type=int, default=8765)
    dash.add_argument("--no-browser", action="store_true")
    dash.add_argument("--offline", action="store_true")
    dash.add_argument("--save", metavar="FILE")
    add("sync", "import ideas and reviews, and record forward decisions", command_sync).add_argument("--offline", action="store_true")
    add("status", "counts and health", command_status, False)
    add("verify", "check every hash in the history", command_verify, False)
    add("ingest", "read idea files from inbox/", command_ingest)
    add("ideas", "list ideas, or show one", command_ideas, False).add_argument("id", nargs="?")
    clear = add("clear", "unblock an idea after reading its flagged text", command_clear)
    clear.add_argument("id")
    clear.add_argument("reason")
    data = add("data", "list saved data, or download some", command_data)
    data.add_argument("provider", nargs="?")
    data.add_argument("symbol", nargs="?", default="SPY")
    data.add_argument("--refresh", action="store_true")
    add("register", "freeze an experiment before running it", command_register).add_argument("spec")
    forward = add("forward", "register a forward test on data that does not exist yet", command_forward)
    forward.add_argument("spec")
    forward.add_argument("--months", type=int, required=True)
    add("forwards", "progress of forward tests", command_forward_status, False)
    add("run", "run a registered experiment", command_run).add_argument("experiment")
    again = add("reproduce", "repeat a finished run and compare", command_reproduce)
    again.add_argument("run_id")
    again.add_argument("--show", type=int, default=12)
    again.add_argument("--json", metavar="FILE")
    again.add_argument("--current-only", action="store_true")
    add("render", "rebuild a run's report page", command_render).add_argument("run_id")
    add("runs", "list runs, including failures", command_runs, False)
    add("multiplicity", "correct p-values for every idea", command_multiplicity, False).add_argument("--alpha", type=float)
    add("review", "import reviews from reviews/", command_review)
    add("findings", "list review findings, or show one", command_findings, False).add_argument("id", nargs="?")
    answer = add("respond", "answer a review finding", command_respond)
    answer.add_argument("id", nargs="?")
    answer.add_argument("decision", nargs="?", choices=("fixed", "accepted", "disputed", "deferred"))
    answer.add_argument("response", nargs="?")
    answer.add_argument("--commit")
    answer.add_argument("--file")
    mark = add("flag", "stop counting a finished run as tradable, with a reason", command_flag)
    mark.add_argument("run_id")
    mark.add_argument("flag", choices=("capacity_unverified", "withdrawn"))
    mark.add_argument("reason")
    mark.add_argument("--finding")
    plan = add("plan", "draft, freeze or show the list of intended tests", command_plan)
    plan.add_argument("action", choices=("draft", "freeze", "show"))
    plan.add_argument("--file")
    plan.add_argument("--name", default="Test plan")
    plan.add_argument("--alpha", type=float, default=0.05)
    add("export", "write the history to ledger/ for Git", command_export)
    add("restore", "rebuild the database from ledger/")
    add("use-history", "take over the history of an older QuantLab folder").add_argument("folder")
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    paths = Paths(find_root()).ensure()
    try:
        if args.command == "dashboard":
            return command_dashboard(paths, args)
        if args.command == "restore":
            restore_ledger(paths.ledger, paths.db).close()
            print(f"Rebuilt {paths.db}")
            return 0
        if args.command == "use-history":
            with single_writer(paths):
                done = use_history(paths, Path(args.folder))
            if done["previous"] is None:
                print(f"This folder already holds everything in the old one ({done['runs']} runs). Nothing was changed.")
                return 0
            print(f"Now using the old history: {done['runs']} runs and {done['files']} other files.")
            print(f"The previous history is in {done['previous']}")
            if done["set_aside"]:
                print(f"These runs are only in that backup now: {', '.join(done['set_aside'])}. Run their experiments again to get them back.")
            return 0
        if args.writes:
            with single_writer(paths):
                con = connect(paths.db)
                try:
                    return args.handler(con, paths, args)
                finally:
                    con.close()
        con = connect(paths.db)
        try:
            return args.handler(con, paths, args)
        finally:
            con.close()
    except KNOWN_ERRORS as error:
        text = error.args[0] if isinstance(error, KeyError) and error.args else error
        print(f"Error: {text}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
