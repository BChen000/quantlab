import json

import pytest

from conftest import batch, idea, spec
from quantlab.cli import main


@pytest.fixture
def shell(lab, monkeypatch, capsys):
    monkeypatch.setenv("QUANTLAB_ROOT", str(lab["paths"].root))

    def call(*args, code=0):
        assert main(list(args)) == code
        out = capsys.readouterr()
        return out.out + out.err

    return call


def test_whole_workflow_from_the_command_line(lab, shell):
    paths = lab["paths"]
    (paths.inbox / "dot.json").write_text(json.dumps(batch(idea())))
    (paths.root / "spec.json").write_text(json.dumps(spec()))
    assert "0 hypotheses" in shell("status")
    assert "1 added" in shell("ingest")
    assert "H-0001" in shell("ideas")
    assert "claim" in shell("ideas", "H-0001")
    assert "SYN" in shell("data", "lean", "SYN")
    assert "E-0001 registered" in shell("register", str(paths.root / "spec.json"))
    assert "already registered" in shell("register", str(paths.root / "spec.json"))
    assert "R-0001" in shell("run", "E-0001")
    assert "reproduced bit for bit with the current code" in shell("reproduce", "R-0001")
    page = paths.reports / "R-0001" / "report.html"
    before = page.read_text()
    page.unlink()
    assert "Rebuilt" in shell("render", "R-0001")
    assert page.read_text() == before
    assert "completed" in shell("runs")
    assert "Ideas corrected for: 1 " in shell("multiplicity")
    assert "No .json or .zip" in shell("review")
    assert "Wrote" in shell("export")
    paths.db.rename(paths.root / "old.db")
    assert "Rebuilt" in shell("restore")
    assert "reproduced" in shell("reproduce", "R-0001")
    assert "History intact: yes" in shell("status")
    assert "Everything matches" in shell("verify")


def test_errors_are_one_line_not_a_traceback(shell):
    for args in (("run", "E-0009"), ("reproduce", "R-0009"), ("data", "nowhere", "X"), ("register", "missing.json")):
        text = shell(*args, code=1)
        assert text.startswith("Error:") and "Traceback" not in text


def test_altered_report_is_noticed(lab, shell):
    paths = lab["paths"]
    (paths.inbox / "dot.json").write_text(json.dumps(batch(idea())))
    (paths.root / "spec.json").write_text(json.dumps(spec(sensitivity={})))
    shell("ingest")
    shell("register", str(paths.root / "spec.json"))
    shell("run", "E-0001")
    target = paths.reports / "R-0001" / "report.json"
    report = json.loads(target.read_text())
    report["result"]["metrics"]["strategy"]["cagr"] = 0.99
    target.write_text(json.dumps(report))
    assert "no longer matches the hash" in shell("reproduce", "R-0001", code=1)
