import hashlib
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from release_guard import archive_gate, study_gate, test_gate as gate_for_tests, verify_manifest, quarantine_dependencies, STUDY_PROOF_KEYS, study_proof_files


def test_immutable_evidence_refuses_tampered_and_traversal(tmp_path):
    file=tmp_path/"evidence.json"
    file.write_bytes(b"original")
    m={"evidence.json":{"bytes":8,"sha256":hashlib.sha256(b"original").hexdigest()}}
    assert verify_manifest(tmp_path,m)==[]
    file.write_bytes(b"modified")
    assert verify_manifest(tmp_path,m)==["changed evidence: evidence.json"]
    assert verify_manifest(tmp_path,{"../secret":m["evidence.json"]})


def test_study_lock_cannot_pass_with_draft_or_stale_commit():
    a,b="a"*40,"b"*64
    draft={"protocol_sha256":b,"code_commit":a,"historical_family_size":39,
           "prospective_joint_decision_family_size":1,"primary_horizon_complete_months":120,
           "primary_bootstrap_seed":26122026,"primary_bootstrap_resamples":10000}
    assert len(study_gate(draft,b,a))>=4
    locked={**draft,"data_feed_terms_vintage_and_required_fields_verified":True,
            "prospective_implementation_independently_verified":True,"formal_lock_status":"locked-inactive",
            "register_time":"2026-12-26T00:00:00+00:00","first_decision":"2026-12-31",
            "first_open":"2027-01-04","terminal_open":"2037-01-02",
            "prospective_activation":False,"scouting_started":False,
            "study_lock_evidence":{k:{"file":k+".json","sha256":"d"*64,"bytes":1} for k in STUDY_PROOF_KEYS}}
    assert study_gate(locked,b,a)==[]
    assert study_gate(locked,b,"c"*40)
    assert study_gate({**locked,"data_feed_terms_vintage_and_required_fields_verified":"yes"},b,a)
    assert study_gate({**locked,"terminal_open":"2038-01-02"},b,a)
    assert study_gate({**locked,"study_lock_evidence":{}},b,a)
    assert study_gate({**locked,"prospective_activation":True},b,a)
    assert len(study_proof_files(locked))==len(STUDY_PROOF_KEYS)


def test_test_result_self_attestation_cannot_hide_missing_or_stale_cases():
    commit="a"*40
    record={"commit":commit,"collected":2,"counts":{"passed":1},"outcomes":{"x":{"outcome":"passed"}},
            "attempts":[{"exit":0,"inventory_matches":True,"journal_finish_matches":True}],
            "test_gate_passed":True,"source_unchanged_before_after":True,"data_scope":"git-tracked code and synthetic fixtures only; no real project data"}
    assert gate_for_tests(commit,["x","y"],record)
    full={**record,"outcomes":{"x":{"outcome":"passed"},"y":{"outcome":"passed"}},"counts":{"passed":2}}
    assert gate_for_tests(commit,["x","y"],full)==[]
    assert gate_for_tests("c"*40,["x","y"],full)


def test_archive_guard_rejects_absent_quarantine_or_missing_preservation():
    assert archive_gate({}, {}, {}, [], {})


def test_quarantine_reconciles_exact_dependencies_not_a_hardcoded_count():
    snapshot="a"*64
    crosswalk=[
        {"run":"R-1","data_refs":[{"sha256":snapshot}]},
        {"run":"R-2","data_refs":[{"sha256":"b"*64}]},
        {"run":"R-3","data_refs":[{"sha256":snapshot}]},
        {"run":"R-4","data_refs":[{"sha256":snapshot}]},
    ]
    record={"dataset_sha256":snapshot,"affected_runs":["R-4","R-1","R-3"]}
    expected,err=quarantine_dependencies(record,crosswalk)
    assert expected=={"R-1","R-3","R-4"} and not err
    assert quarantine_dependencies({**record,"affected_runs":["R-1","R-2","R-3"]},crosswalk)[1]
    assert quarantine_dependencies({**record,"affected_runs":["R-1","R-1","R-3"]},crosswalk)[1]
    assert quarantine_dependencies(record,crosswalk+[crosswalk[0]])[1]
