"""Evidence-only release gate. No price files, market access, imports, or activation.

A true engineering gate is not an authorization to scout, register, simulate,
or trade. A formal inactive study lock is checked separately and fail-closed.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
from datetime import datetime, date, timezone
import re
import sqlite3
import subprocess
import zipfile

from offline_test_runner import summarize, read_events, collection, classifications, pending, checkout_digest, ARCHIVE_ROOTS

HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
PROTECTED_CUTOFF = "2021-03-31"
HISTORIC_REVIEW_ARCHIVE = "0295dd43f754f651e480242f828c1e7469cb6c6a1af0bbb9ef0821ec21cce5c5"
PRIOR_EVIDENCE_ZIP = "a6a906d6ec367e97c24272648bc92125eb6e0a02184d1807edecb4fb3be7ceea"
STUDY_PROOF_KEYS = frozenset({"provider_entitlement","auction_and_vintage_qualification",
    "corporate_action_availability_qualification","independent_adapter_validation",
    "frozen_exchange_calendar","immutable_registration_manifest"})
MISSING_MINUTE_SHA = "e9247ca4f9f7ac6d4ecc2273b9e37065335bceb5f8e1666e287461b75a94eb7d"


def sha(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_manifest(root: Path, manifest: dict) -> list[str]:
    errors = []
    for name, entry in manifest.items():
        path = (root / name).resolve()
        if root.resolve() not in path.parents or not HEX64.fullmatch(str(entry.get("sha256", ""))):
            errors.append(f"invalid evidence path or hash: {name}")
            continue
        if not path.is_file():
            errors.append(f"missing evidence: {name}")
        elif path.stat().st_size != entry.get("bytes") or sha(path) != entry["sha256"]:
            errors.append(f"changed evidence: {name}")
    return errors


def test_gate(commit: str, inventory: list[str], report: dict) -> list[str]:
    errors = []
    if not HEX40.fullmatch(commit) or report.get("commit") != commit:
        errors.append("test evidence is stale for this source commit")
    if not isinstance(inventory, list) or not inventory or len(inventory) != len(set(inventory)):
        return errors + ["test inventory empty or duplicated"]
    try:
        check = summarize(inventory, report["outcomes"], report["attempts"])
    except (KeyError, TypeError, ValueError):
        return errors + ["test journal or inventory malformed"]
    if report.get("collected") != len(inventory) or report.get("counts") != check["counts"]:
        errors.append("test summary does not reconcile to the inventory")
    if report.get('source_unchanged_before_after') is not True:
        errors.append('tested source checkout not proven unchanged')
    if report.get("test_gate_passed") is not True or check["test_gate_passed"] is not True:
        errors.append("test gate did not pass: failed, pending, unexpected skip, or unrecovered process")
    # Require explicit checkout-scope declaration, not a truthy generic flag.
    if report.get("data_scope") != "git-tracked code and synthetic fixtures only; no real project data":
        errors.append("code-only test scope not established")
    return errors


def journal_gate(directory: Path, inventory: list[str], report: dict) -> list[str]:
    errors, outcomes = [], {}
    if collection(read_events(directory/"collection.events.jsonl")) != inventory:
        errors.append("collection journal and inventory differ")
    for a in report.get("attempts", []):
        label=a["label"]
        if not re.fullmatch(r"shard-\d+-\d+", label):
            errors.append("invalid shard journal label")
            continue
        events=read_events(directory/(label+".events.jsonl"))
        ids=collection(events)
        if (len(ids)!=a["requested"] or not set(ids)<=set(inventory)
                or set(ids)&set(outcomes)
                or any(node.split("::",1)[0]!=a["module"] for node in ids)):
            errors.append(f"shard inventory does not match requested unique tests: {label}")
        actual=classifications(events,ids)
        if len(actual)!=a["finished"] or pending(ids,actual)!=a["remaining"]:
            errors.append(f"shard result does not match event journal: {label}")
        if set(outcomes)&set(actual):
            errors.append(f"duplicate completed test IDs: {label}")
        outcomes.update(actual)
    if outcomes != report["outcomes"]:
        errors.append("aggregate outcomes do not match append-only journals")
    if checkout_digest(directory/"checkout") != load(directory/"source-manifest.json"):
        errors.append("code-only test checkout no longer matches recorded source bytes")
    return errors


def quarantine_dependencies(missing: dict, crosswalk: list[dict]) -> tuple[set[str], list[str]]:
    expected=set()
    seen=set()
    errors=[]
    for row in crosswalk:
        rid=row.get("run")
        if not rid:
            continue
        if rid in seen:
            errors.append(f"duplicate run in crosswalk: {rid}")
        seen.add(rid)
        refs=json.loads(row["data_refs"]) if isinstance(row["data_refs"],str) else row["data_refs"]
        if not isinstance(refs,list) or any(not isinstance(ref,dict) or "sha256" not in ref for ref in refs):
            errors.append(f"invalid frozen data refs for {rid}")
            continue
        if any(ref["sha256"]==missing["dataset_sha256"] for ref in refs):
            expected.add(rid)
    actual=missing.get("affected_runs",[])
    if not expected or len(actual)!=len(set(actual)) or set(actual)!=expected:
        errors.append("quarantine run IDs do not exactly match frozen crosswalk dependencies")
    return expected,errors


def archive_gate(metadata: dict, history: dict, review: dict, datasets: list[dict], findings: dict,
                 crosswalk: list[dict] | None = None) -> list[str]:
    errors = []
    if metadata.get("archive_sha256") != HISTORIC_REVIEW_ARCHIVE or history.get("archive_hash") != HISTORIC_REVIEW_ARCHIVE:
        errors.append("baseline archive does not match independently reviewed archive")
    if metadata.get("archive_unsafe_paths") != [] or metadata.get("archive_crc_bad") is not None:
        errors.append("baseline archive path/CRC safety not verified")
    coverage = metadata.get("coverage", {})
    if (metadata.get("hypotheses"), metadata.get("experiments"), metadata.get("runs")) != (39, 27, 52):
        errors.append("baseline registry counts do not reconcile")
    if coverage != {"executable": 12, "reference-only": 2, "deferred": 24, "covered as variant of DOT-Y2.1": 1}:
        errors.append("baseline hypothesis dispositions do not reconcile")
    if metadata.get("intake_matches_ledger") is not True:
        errors.append("DOT intake crosswalk not verified")
    for field in ("original_desktop_files_unchanged", "original_db_unchanged", "old_report_data_review_files_unchanged", "event_chain_valid"):
        if history.get(field) is not True:
            errors.append(f"history preservation missing: {field}")
    if history.get("prospective_decisions") != 0:
        errors.append("prospective decision records unexpectedly exist")
    if review.get("prior_records_preserved") is not True or review.get("second_import_identical_database_rows") is not True:
        errors.append("review import not proven idempotent/preserving history")
    hashes = review.get("verified_run_hashes", [])
    if len(hashes) != 12 or len({r.get("run") for r in hashes}) != 12 or any(not HEX64.fullmatch(str(r.get("result_sha256",""))) for r in hashes):
        errors.append("latest archive review hashes do not reconcile")
    missing = [d for d in datasets if d.get("snapshot_exists") is not True]
    if len(datasets) != 5 or len(missing) != 1 or missing[0].get("dataset_sha256") != MISSING_MINUTE_SHA:
        errors.append("expected frozen dataset/quarantine manifest not reconciled")
    else:
        expected, quarantine_errors = quarantine_dependencies(missing[0], crosswalk or [])
        errors.extend(quarantine_errors)
        if len({r.get("run") for r in (crosswalk or []) if r.get("run")}) != metadata.get("runs"):
            errors.append("crosswalk does not cover every archived run")
    dispositions = findings.get("dispositions", {})
    for fid in ("F-0048","F-0049","F-0050","F-0051","F-0053","F-0058","F-0059","F-0060","F-0061"):
        if dispositions.get(fid, {}).get("decision") != "deferred":
            errors.append(f"quarantined historical finding not explicitly deferred: {fid}")
    return errors


def live_history_gate(evidence: Path, repo: Path) -> list[str]:
    """Opaque hashes and metadata only: no report JSON results or price frames."""
    errors=[]
    manifest=load(evidence/"immutable-manifests.json")
    original=evidence.parent/"quantlab-1.5"
    original_archive=evidence.parent/"quantlab-1.5.zip"
    if not original_archive.is_file() or sha(original_archive)!=HISTORIC_REVIEW_ARCHIVE:
        errors.append("original archive bytes no longer match")
    for folder, recorded in ((original,manifest["original"]),(repo,manifest["archive"])):
        for name, expected in recorded.items():
            if folder==repo and not name.startswith(("reports/","data/","reviews/")):
                continue
            path=(folder/name).resolve()
            if folder.resolve() not in path.parents or not path.is_file() or sha(path)!=expected:
                errors.append(f"immutable file missing/changed: {folder.name}/{name}")
    summary=load(evidence/"audit-metadata-summary.json")
    if not (original/"quantlab.db").is_file() or sha(original/"quantlab.db")!=summary["original_db_sha256"]:
        errors.append("original database bytes changed")
    with (evidence/"metadata-crosswalk.csv").open(newline="") as f:
        expected_runs={r["run"]:r["run_sha256"] for r in csv.DictReader(f) if r["run"]}
    for r in load(evidence/"final-history-integrity.json")["new_runs"]:
        expected_runs[r["id"]]=r["result_sha256"]
    if len(expected_runs)!=55:
        errors.append("expected 52 preserved run hashes plus three verified successors")
    db=repo/"quantlab.db"
    if not db.is_file() or db.is_symlink():
        return errors+["sealed database missing or linked"]
    con=sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1",uri=True)
    con.row_factory=sqlite3.Row
    try:
        if {r["id"]:r["result_sha256"] for r in con.execute("SELECT id,result_sha256 FROM runs WHERE status='completed'")}!=expected_runs:
            errors.append("immutable archived/successor run hashes no longer reconcile")
        if con.execute("SELECT COUNT(*) FROM prospective_decisions").fetchone()[0]!=0:
            errors.append("unexpected prospective decision records")
        prev="0"*64
        for seq,r in enumerate(con.execute("SELECT seq,at,kind,ref,payload_json,prev_sha256,sha256 FROM events ORDER BY seq"),1):
            digest=hashlib.sha256("\n".join((str(r["seq"]),r["at"],r["kind"],r["ref"],r["payload_json"],prev)).encode()).hexdigest()
            if r["seq"]!=seq or r["prev_sha256"]!=prev or r["sha256"]!=digest:
                errors.append("current event chain invalid")
                break
            prev=digest
    finally:
        con.close()
    seal=load(repo/".quantlab-audit-sealed")
    asset=set(seal.get("allowed_asset_snapshot_sha256",[]))
    cash=set(seal.get("cash_only_snapshot_sha256",[]))
    pins=seal.get("snapshot_file_sha256",{})
    expected_assets={d["dataset_sha256"] for d in load(evidence/"dataset-manifest.json")
                     if d["snapshot_exists"] is True and d["kind"]!="monthly_returns"}
    expected_cash={d["dataset_sha256"] for d in load(evidence/"dataset-manifest.json")
                   if d["snapshot_exists"] is True and d["kind"]=="monthly_returns"}
    if asset!=expected_assets or cash!=expected_cash or asset&cash or set(pins)!=asset|cash:
        errors.append("sealed snapshot roles do not partition four exact available files with proxy cash-only")
    if MISSING_MINUTE_SHA in pins:
        errors.append("quarantined minute snapshot appears in permitted roles")
    for digest, bytehash in pins.items():
        path=repo/"data"/"snapshots"/(digest+".parquet")
        if not HEX64.fullmatch(digest) or not HEX64.fullmatch(bytehash) or not path.is_file() or path.is_symlink() or sha(path)!=bytehash:
            errors.append(f"sealed snapshot byte hash mismatch: {digest}")
    return errors


def study_proof_files(study: dict) -> dict:
    records=study.get("study_lock_evidence",{})
    if not isinstance(records,dict):
        return {}
    return {record.get("file"):{"sha256":record.get("sha256"),"bytes":record.get("bytes")}
            for record in records.values() if isinstance(record,dict) and isinstance(record.get("file"),str)}


def study_gate(study: dict, protocol_hash: str, commit: str) -> list[str]:
    errors = []
    if not HEX64.fullmatch(protocol_hash) or study.get("protocol_sha256") != protocol_hash:
        errors.append("prospective protocol text hash missing/mismatched")
    if study.get("code_commit") != commit:
        errors.append("study manifest does not pin the current reviewed source")
    if study.get("data_feed_terms_vintage_and_required_fields_verified") is not True:
        errors.append("free updating source terms, vintage, availability, opens/closes, splits and dividend payment/ex-date verification missing")
    if study.get("prospective_implementation_independently_verified") is not True:
        errors.append("complete independent prospective implementation not certified")
    if study.get("formal_lock_status") != "locked-inactive":
        errors.append("formal immutable inactive study lock not recorded")
    records=study.get("study_lock_evidence",{})
    proof_files=study_proof_files(study)
    if (not isinstance(records,dict) or set(records)!=STUDY_PROOF_KEYS or len(proof_files)!=len(STUDY_PROOF_KEYS)
            or any(not HEX64.fullmatch(str(v.get("sha256",""))) or not isinstance(v.get("bytes"),int)
                   or isinstance(v.get("bytes"),bool) or v["bytes"]<=0 for v in proof_files.values())):
        errors.append("formal study evidence must pin distinct provider, adapter, vintage, calendar and registration proof files")
    if study.get("prospective_activation") is not False or study.get("scouting_started") is not False:
        errors.append("formal study lock must remain inactive; no automatic scouting")
    required = {"historical_family_size": 39, "prospective_joint_decision_family_size": 1,
                "primary_horizon_complete_months": 120, "primary_bootstrap_seed": 26122026,
                "primary_bootstrap_resamples": 10000}
    for k,v in required.items():
        if study.get(k) != v:
            errors.append(f"locked study parameter differs: {k}")
    try:
        registered = datetime.fromisoformat(study["register_time"])
        if registered.tzinfo is None:
            raise ValueError
        decision, opening, terminal = (date.fromisoformat(study[k]) for k in ("first_decision","first_open","terminal_open"))
        if not registered.astimezone(timezone.utc).date() < decision < opening < terminal:
            raise ValueError
        if (terminal.year-opening.year)*12+terminal.month-opening.month != 120:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        errors.append("actual future registration and 120-month scoring chronology not frozen")
    return errors


def evaluate(evidence: Path, repo: Path, tests: Path, study_manifest: Path | None = None) -> dict:
    evidence, repo, tests = evidence.resolve(), repo.resolve(), tests.resolve()
    commit=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
    errors=[]
    if subprocess.check_output(["git","-C",str(repo),"status","--porcelain","--","src","tests","tools","docs","pyproject.toml",".quantlab-audit-sealed"],text=True).strip():
        errors.append("source is not a frozen clean commit")
    manifest=load(evidence/"evidence-files-manifest.json")
    prior_bundle=evidence/"QuantLab_M3_Audit_Evidence.zip"
    if not prior_bundle.is_file() or sha(prior_bundle)!=PRIOR_EVIDENCE_ZIP:
        errors.append("previous audit evidence ZIP is missing or no longer matches its checkpoint hash")
    else:
        with zipfile.ZipFile(prior_bundle) as archive:
            if archive.read("evidence-files-manifest.json")!=(evidence/"evidence-files-manifest.json").read_bytes():
                errors.append("prior manifest not identical to the pinned evidence ZIP")
    errors+=verify_manifest(evidence,manifest)
    inventory, report=load(tests/"inventory.json"), load(tests/"result.json")
    errors+=test_gate(commit,inventory,report)
    errors+=journal_gate(tests,inventory,report)
    archive_bytes=subprocess.check_output(["git","-C",str(repo),"archive","--format=tar",commit,"--",*ARCHIVE_ROOTS])
    if hashlib.sha256(archive_bytes).hexdigest()!=report.get("code_archive_sha256"):
        errors.append("frozen source archive hash does not match current commit")
    datasets=load(evidence/"dataset-manifest.json")
    with (evidence/"metadata-crosswalk.csv").open(newline="") as f:
        crosswalk=list(csv.DictReader(f))
    errors+=archive_gate(load(evidence/"audit-metadata-summary.json"), load(evidence/"final-history-integrity.json"),
                          load(evidence/"review-import-evidence.json"), datasets,
                          load(evidence/"finding-dispositions.json"),crosswalk)
    missing=next((d for d in datasets if d.get("dataset_sha256")==MISSING_MINUTE_SHA),None)
    dependent_ids=sorted(quarantine_dependencies(missing,crosswalk)[0]) if missing else []
    if not (repo/".quantlab-audit-sealed").is_file():
        errors.append("audit holdout marker absent")
    else:
        errors+=live_history_gate(evidence,repo)
    study_path=(study_manifest or evidence/"SPY-RISK-01-inactive-manifest.json").resolve()
    study_doc=load(study_path)
    study=study_gate(study_doc,sha(evidence/"SPY-RISK-01-protocol-snapshot.md"),commit)
    study+=verify_manifest(study_path.parent,study_proof_files(study_doc))
    return {"current_commit":commit,"engineering_evidence_valid":not errors,
            "study_lock_valid":not study,"scouting_prerequisites_met":not(errors or study),
            "engineering_blockers":errors,"study_blockers":study,
            "minute_data_quarantine":{"status":"blocked until exact snapshot recovered","snapshot_sha256":MISSING_MINUTE_SHA,
                                       "dependent_run_count":len(dependent_ids),"dependent_run_ids":dependent_ids},
            "automatic_scouting":False,"prospective_activation_authorized":False,"live_trading_authorized":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--evidence",type=Path,required=True)
    parser.add_argument("--tests",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--study-manifest",type=Path)
    args=parser.parse_args()
    try:
        result=evaluate(args.evidence,args.repo,args.tests,args.study_manifest)
    except (OSError,KeyError,ValueError,TypeError,subprocess.SubprocessError) as exc:
        result={"engineering_evidence_valid":False,"study_lock_valid":False,"scouting_prerequisites_met":False,
                "engineering_blockers":[f"evidence unreadable or invalid: {type(exc).__name__}: {exc}"],
                "automatic_scouting":False,"prospective_activation_authorized":False,"live_trading_authorized":False}
    text=json.dumps(result,indent=2)+"\n"
    if args.output:
        with args.output.open("x",encoding="utf-8") as f:f.write(text)
    print(text,end="")
    return 0 if result.get("scouting_prerequisites_met") is True else 2


if __name__=="__main__":
    raise SystemExit(main())
