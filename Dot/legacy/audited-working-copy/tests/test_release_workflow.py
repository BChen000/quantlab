"""Release runner logic is checked without using old runs or market data."""
import json
import subprocess
import sys

import pytest

from tools.offline_test_runner import (ALLOW_HISTORICAL_SKIP, NETWORK_GUARD, classifications,
                                       collection, pending, read_events, retryable_exit, summarize)


def phase(node, when, outcome):
    return {"type":"phase","id":node,"phase":when,"outcome":outcome}


def complete(node):
    return [phase(node,"setup","passed"),phase(node,"call","passed"),phase(node,"teardown","passed")]


def test_crash_recovers_only_incomplete_and_never_retries_failure():
    nodes=["a","b","c","d"]
    events=complete("a")+[phase("b","setup","passed"),phase("b","call","failed"),
                          phase("c","setup","passed"),phase("c","call","passed")]
    got=classifications(events,nodes)
    assert got["a"]["outcome"]=="passed" and got["b"]["outcome"]=="failed"
    assert pending(nodes,got)==["c","d"]
    assert retryable_exit(-11) and retryable_exit(139) and retryable_exit(None,True)
    assert not retryable_exit(1)
    recovered=classifications(complete("c")+complete("d"),["c","d"])
    summary=summarize(nodes,{**got,**recovered},[{"exit":139,"recovered":True,"inventory_matches":True}])
    assert summary["all_collected_accounted"] and not summary["test_gate_passed"]


def test_release_gate_requires_exact_inventory_and_known_skips():
    skipped=next(iter(ALLOW_HISTORICAL_SKIP))
    outcomes=classifications(complete("a")+[phase(skipped,"setup","skipped"),phase(skipped,"teardown","passed")],["a",skipped])
    assert summarize(["a",skipped],outcomes,[{"exit":0,"inventory_matches":True,"journal_finish_matches":True}])["test_gate_passed"]
    assert not summarize(["a",skipped],{"a":outcomes["a"]},[])["test_gate_passed"]
    assert not summarize(["a",skipped],outcomes,[{"exit":139,"recovered":False,"inventory_matches":True}])["test_gate_passed"]
    assert not summarize(["a",skipped],outcomes,[{"exit":0,"inventory_matches":False,"journal_finish_matches":True}])["test_gate_passed"]
    assert not summarize(["a",skipped],outcomes,[{"exit":0,"inventory_matches":True,"journal_finish_matches":False}])["test_gate_passed"]
    odd=classifications([phase("new","setup","skipped"),phase("new","teardown","passed")],["new"])
    assert not summarize(["new"],odd,[])["test_gate_passed"]
    with pytest.raises(ValueError,match="Inventory"):
        summarize(["a","a"],outcomes,[])


def test_collection_and_journal_reject_duplicates_and_midstream_corruption(tmp_path):
    with pytest.raises(ValueError):
        collection([{"type":"collection","ids":["a","a"]}])
    with pytest.raises(ValueError):
        classifications(complete("a")+[phase("a","call","passed")],["a"])
    path=tmp_path/"events.jsonl"
    path.write_text(json.dumps(phase("a","setup","passed"))+"\n{")
    assert len(read_events(path))==1
    path.write_text("{\n"+json.dumps(phase("a","call","passed"))+"\n")
    with pytest.raises(ValueError,match="nonterminal"):
        read_events(path)


def test_network_fence_rejects_external_socket_and_dns_and_allows_loopback(tmp_path):
    (tmp_path/"sitecustomize.py").write_text(NETWORK_GUARD)
    code="""import socket
s=socket.socket()
try:
    s.connect(('203.0.113.1', 80))
except PermissionError:
    pass
else: raise AssertionError('network escaped')
try:
    socket.getaddrinfo('example.test', 80)
except PermissionError:
    pass
else: raise AssertionError('DNS escaped')
with socket.socket() as local:
    local.bind(('127.0.0.1',0)); local.listen()
    with socket.create_connection(local.getsockname(), timeout=2) as peer:
        conn,addr=local.accept();conn.close()
"""
    import os
    env={**os.environ,"PYTHONPATH":str(tmp_path)}
    result=subprocess.run([sys.executable,"-c",code],env=env,capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_runner_excludes_committed_data_and_produces_reconciled_journals(tmp_path):
    from pathlib import Path
    from tools.offline_test_runner import run
    repo=tmp_path/"repo";repo.mkdir()
    for dirname in ("src","tests","tools","docs","data"):
        (repo/dirname).mkdir()
    (repo/"src"/"dummy.py").write_text("VALUE = 1\n")
    (repo/"docs"/"note.md").write_text("synthetic only\n")
    (repo/"README.md").write_text("fixture\n")
    (repo/"requirements.lock").write_text("fixture\n")
    (repo/"pyproject.toml").write_text("[tool.pytest.ini_options]\ntestpaths=['tests']\n")
    (repo/"data"/"private.csv").write_text("not copied\n")
    plugin=Path(__file__).resolve().parents[1]/"tools"/"pytest_audit_plugin.py"
    (repo/"tools"/plugin.name).write_bytes(plugin.read_bytes())
    (repo/"tests"/"test_fixture.py").write_text(
        "from pathlib import Path\ndef test_no_data():\n    assert not Path('data').exists()\n"
    )
    def git(*cmd):
        subprocess.run(["git","-C",str(repo),*cmd],check=True,capture_output=True)
    git("init","-q");git("add",".")
    git("-c","user.name=Audit fixture","-c","user.email=audit@local.invalid","-c","core.hooksPath=/dev/null","commit","-qm","synthetic fixture")
    out=tmp_path/"evidence"
    result=run(repo,out)
    assert result["test_gate_passed"] and result["collected"]==1 and result["counts"]=={"passed":1}
    assert result["source_unchanged_before_after"] and not (out/"checkout"/"data").exists()
    sys.path.insert(0,str(plugin.parent))
    try:
        from release_guard import journal_gate
        assert journal_gate(out,["tests/test_fixture.py::test_no_data"],result)==[]
        (out/"checkout"/"src"/"dummy.py").write_text("tampered")
        assert any("source bytes" in why for why in journal_gate(out,["tests/test_fixture.py::test_no_data"],result))
    finally:
        sys.path.remove(str(plugin.parent))
