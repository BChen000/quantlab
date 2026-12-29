from pathlib import Path
import json, hashlib
here=Path(__file__).parent
previous=here.parent/'SPY-RISK-01-workflow-v2-inactive-manifest.json'
doc=json.loads(previous.read_text())
files=['QUALIFICATION_AND_RELEASE_DECISION.md','calendar_projection.py','illustrative-calendar-not-registration.json','calendar-validation.log','rechecked-v2-release-gate.json']
assert doc['formal_lock_status']=='blocked-inactive' and doc['study_lock_evidence']=={} and doc['register_time'] is None
assert all(doc[k] is None for k in ('first_decision','first_open','terminal_open'))
doc.update(status='registration v3 planning draft only; no formal or external registration', previous_manifest_sha256=hashlib.sha256(previous.read_bytes()).hexdigest(), draft_artifacts={name:{'sha256':hashlib.sha256((here/name).read_bytes()).hexdigest(),'bytes':(here/name).stat().st_size} for name in files}, current_gate={'engineering_evidence_valid':True,'study_lock_valid':False,'scouting_prerequisites_met':False,'restricted_discovery_policy_approved':False,'restricted_queue_implemented_and_validated':False,'scouting_authorized':False,'canonical_intake_authorized':False}, source_qualification_status='no complete free source qualified; direct Treasury CC0 candidate secondary only', calendar_status='three official years crosschecked; remainder projection; rule decision pending; no real registration', btc_quarantine_dependent_count=25)
(here/'SPY-RISK-01-v3-draft-inactive-manifest.json').write_text(json.dumps(doc,indent=2)+'\n')
print('Draft preserves null chronology, empty actual proofs and closed gates; hash-pinned',len(files),'planning-only artifacts')
