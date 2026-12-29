import http.client
import json
import shutil
import time
import zipfile

import pytest

from conftest import batch, idea, spec
from quantlab.dashboard import build_state, page, serve
from quantlab.db import connect, integrity_problems, rows
from quantlab.experiment import register, run
from quantlab.history import HistoryError, use_history
from quantlab.intake import IntakeError, submit
from quantlab.paths import Paths
from quantlab.reviews import ingest_reviews, list_findings, respond, runs_waiting_for_review
from quantlab.sync import Busy, single_writer, sync

TODAY = "2015-06-01"


@pytest.fixture
def finished(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, spec(sensitivity={}), today=TODAY)["id"])
    digest = con.execute("SELECT result_sha256 FROM runs").fetchone()[0]
    return {**seeded_lab, "run": run_id, "digest": digest}


def review(lab, **changes):
    base = {
        "schema_version": "1.0", "reviewer": "codex", "run_id": lab["run"], "result_sha256": lab["digest"],
        "verdict": "request_changes", "reproduced": True, "summary": "Two notes.",
        "findings": [
            {"severity": "major", "category": "statistics", "statement": "first", "evidence": "e1", "location": "a.py:1"},
            {"severity": "note", "category": "code", "statement": "second", "evidence": "e2"},
        ],
    }
    return {**base, **changes}


def test_audit_zip_is_imported_and_kept(finished):
    con, paths = finished["con"], finished["paths"]
    with zipfile.ZipFile(paths.reviews / "QuantLab_Audit.zip", "w") as archive:
        archive.writestr("QuantLab_Audit/README.md", "# Audit")
        archive.writestr("QuantLab_Audit/reviews/one.json", json.dumps(review(finished)))
        archive.writestr("QuantLab_Audit/reviews/two.json", json.dumps(review(finished, summary="Another", findings=[])))
        archive.writestr("QuantLab_Audit/data/other.json", json.dumps({"not": "a review"}))
        archive.writestr("__MACOSX/junk", "x")
    outcomes = ingest_reviews(con, paths)
    assert [o["accepted"] for o in outcomes] == [True, True]
    assert con.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 2
    assert [f["statement"] for f in list_findings(con)] == ["first", "second"]
    kept = next(paths.audits.iterdir())
    assert (kept / "QuantLab_Audit" / "README.md").read_text() == "# Audit"
    assert not list(paths.reviews.glob("*.zip")) and runs_waiting_for_review(con) == []


def test_importing_the_same_review_twice_changes_nothing(finished):
    con, paths = finished["con"], finished["paths"]
    for _ in range(2):
        (paths.reviews / "r.json").write_text(json.dumps(review(finished)))
        outcome = ingest_reviews(con, paths)[0]
    assert outcome["accepted"] and not outcome["new"]
    assert len(list_findings(con)) == 2


def test_common_wording_differences_are_understood_and_reported(finished):
    con, paths = finished["con"], finished["paths"]
    loose = review(finished, verdict="Changes Requested", reviewer="Codex", result_sha256="sha256:" + finished["digest"].upper(), extra="kept")
    loose["findings"] = [{"severity": "High", "category": "Look-ahead bias", "statement": "s", "evidence": "e", "title": "t"}]
    (paths.reviews / "r.json").write_text(json.dumps(loose))
    outcome = ingest_reviews(con, paths)[0]
    assert outcome["accepted"] and any("major" in c for c in outcome["changes"])
    assert list_findings(con)[0]["severity"] == "major" and list_findings(con)[0]["category"] == "other"
    stored = json.loads(con.execute("SELECT payload_json FROM reviews").fetchone()[0])
    assert stored == loose


@pytest.mark.parametrize("name", ["../evil.json", "/abs.json", "a/../../evil.json"])
def test_unsafe_archives_are_refused(finished, name):
    paths = finished["paths"]
    with zipfile.ZipFile(paths.reviews / "bad.zip", "w") as archive:
        archive.writestr(name, "{}")
    outcome = ingest_reviews(finished["con"], paths)[0]
    assert not outcome["accepted"] and "unsafe" in outcome["problem"]
    assert not list(paths.audits.iterdir()) and list((paths.reviews / "rejected").glob("*.reason.txt"))


def test_findings_are_answered_without_losing_earlier_answers(finished):
    con, paths = finished["con"], finished["paths"]
    (paths.reviews / "r.json").write_text(json.dumps(review(finished)))
    ingest_reviews(con, paths)
    respond(con, "F-0001", "accepted", "Will fix it")
    respond(con, "F-0001", "fixed", "Fixed with a test", "abc123")
    assert list_findings(con)[0]["decision"] == "fixed"
    assert con.execute("SELECT COUNT(*) FROM finding_responses").fetchone()[0] == 2
    with pytest.raises(IntakeError):
        respond(con, "F-0009", "fixed", "No such finding")


def test_dot_files_in_other_shapes(lab):
    con, paths = lab["con"], lab["paths"]
    (paths.inbox / "a.jsonl").write_text(json.dumps(idea("L-1")) + "\n" + json.dumps(idea("L-2", family="momentum")) + "\n")
    (paths.inbox / "b.md").write_text("Here you go:\n```json\n" + json.dumps(batch(idea("M-1", family="value"))) + "\n```\nDone.")
    (paths.inbox / "c.json").write_text(json.dumps([idea("N-1", family="carry"), idea("N-2", family="tea leaves")]))
    done = sync(con, paths, network=False)
    assert [len(o["added"]) for o in done["ideas"]] == [2, 1, 1]
    request = open(done["ideas"][2]["fix_request"]).read()
    assert "N-2" in request and "N-1" not in request
    assert (paths.ledger / "hypotheses.jsonl").read_text().count("\n") == 4


def test_missing_ideas_count_against_the_rest(lab):
    con = lab["con"]
    submit(con, {**batch(idea("A"), idea("B", family="momentum")), "total_collected": 38})
    state = build_state(con, lab["paths"])
    assert state["accounting"]["counts"]["declared_but_missing"] == 36
    assert state["accounting"]["ideas_corrected_for"] == 38
    assert any("never sent: 36" in a["text"] for a in state["attention"])


def test_half_written_files_are_left_alone(lab):
    (lab["paths"].inbox / "new.json").write_text(json.dumps(batch(idea())))
    assert sync(lab["con"], lab["paths"], network=False, only_settled=True)["ideas"] == []
    assert len(sync(lab["con"], lab["paths"], network=False)["ideas"]) == 1


def test_only_one_writer_at_a_time(lab):
    with single_writer(lab["paths"]):
        with pytest.raises(Busy):
            with single_writer(lab["paths"], wait=False):
                pass


def ask(port, path, host=None, method="GET"):
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    link.request(method, path, headers={"Host": host or f"127.0.0.1:{port}"})
    reply = link.getresponse()
    return reply.status, reply.read(), dict(reply.getheaders())


def test_dashboard_serves_only_this_computer_and_only_reports(finished):
    server, stop = serve(finished["paths"], 0, network=False)
    port = server.server_address[1]
    import threading

    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert server.server_address[0] == "127.0.0.1"
        status, body, headers = ask(port, "/")
        assert status == 200 and b"QuantLab" in body and "default-src 'none'" in headers["Content-Security-Policy"]
        state = json.loads(ask(port, "/api/state")[1])
        assert state["results"][0]["id"] == finished["run"]
        assert ask(port, f"/reports/{finished['run']}/report.html")[0] == 200
        for path in ("/quantlab.db", "/reports/../quantlab.db", "/reports/R-0001/../../quantlab.db", "/reports/R-0001/secret.txt", "/reports/R-9999/report.html"):
            assert ask(port, path)[0] == 404
        assert ask(port, "/api/state", host="evil.example")[0] == 403
        assert ask(port, "/api/state", method="POST")[0] == 501
        (finished["paths"].inbox / "late.json").write_text(json.dumps(batch(idea("Z", family="momentum"))))
        for _ in range(60):
            if len(json.loads(ask(port, "/api/state")[1])["ideas"]) == 2:
                break
            time.sleep(0.25)
        else:
            raise AssertionError("The dashboard did not import the new file.")
    finally:
        stop.set()
        server.shutdown()
        server.server_close()


def test_saved_dashboard_cannot_be_injected(lab):
    submit(lab["con"], batch(idea(title="</script><img src=x onerror=alert(1)>")))
    text = page(build_state(lab["con"], lab["paths"]))
    assert "<img src=x" not in text and text.count("</script>") == 2


def test_old_folder_history_can_be_taken_over(finished, tmp_path):
    con, paths = finished["con"], finished["paths"]
    con.commit()
    fresh = Paths(tmp_path / "new")
    shutil.copytree(paths.root, fresh.root, ignore=shutil.ignore_patterns("new", "*.lock"))
    submit(con, batch(idea("later", family="momentum")))
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    done = use_history(fresh, paths.root)
    twin = connect(fresh.db)
    assert done["runs"] == 1 and integrity_problems(twin) == []
    assert rows(twin, "SELECT external_id FROM hypotheses") == [{"external_id": "T-1"}, {"external_id": "later"}]
    assert (done["previous"] / "quantlab.db").exists()
    twin.close()


def test_a_different_lab_is_not_taken_over(finished, tmp_path):
    other = Paths(tmp_path / "other").ensure()
    con = connect(other.db)
    submit(con, batch(idea("else")))
    con.close()
    with pytest.raises(HistoryError, match="different lab"):
        use_history(finished["paths"], other.root)
    assert finished["paths"].db.exists()


def test_tampering_is_reported(finished):
    con = finished["con"]
    assert integrity_problems(con) == []
    con.execute("DROP TRIGGER experiments_no_update")
    con.execute("UPDATE experiments SET spec_json = REPLACE(spec_json, '\"slippage_bps\":3', '\"slippage_bps\":0')")
    assert integrity_problems(con) == ["E-0001 does not match its hash"]


def test_version_1_database_is_upgraded_in_place(tmp_path):
    from quantlab.db import _create_version_1, log_event

    import sqlite3

    raw = sqlite3.connect(tmp_path / "old.db")
    raw.row_factory = sqlite3.Row
    _create_version_1(raw)
    log_event(raw, "dataset_saved", "x", {})
    raw.execute("INSERT INTO datasets VALUES ('x','lean','SPY','bars','2000-01-01','2001-01-01',2,'u','r','{}','{}','t')")
    raw.commit()
    raw.close()
    con = connect(tmp_path / "old.db")
    assert integrity_problems(con) == []
    assert rows(con, "SELECT provider, dataset_sha256 FROM downloads") == [{"provider": "lean", "dataset_sha256": "x"}]
    assert [e["kind"] for e in rows(con, "SELECT kind FROM events ORDER BY seq")] == ["dataset_saved", "schema_upgraded", "schema_upgraded", "schema_upgraded"]
    assert len(list((tmp_path / "backups").iterdir())) == 1
