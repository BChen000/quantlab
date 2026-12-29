"""Evidence-only independent discovery readiness gate. Does not authorize or initiate any discovery."""
from __future__ import annotations
import hashlib,json,pathlib,re,subprocess,sys
import discovery_worker as worker
import verify_registry,verify_calendar,verify_live_queue
from readiness_logic import decide, REQUIRED
HERE=pathlib.Path(__file__).resolve().parent; BASE=HERE.parent; Q=BASE/'discovery-v4'; REPO=BASE/'working-copy'; PY=worker.PYTHON
EXPECTED_COMMIT='bce2d126c09856c502ead7632ca033ee556d83e5'
EXPECTED_SEAL='7f571636af4fb7a6ac116275fdbce61aebaf526853404417af5723332cc6f7d8'
BTC_HASH='e9247ca4f9f7ac6d4ecc2273b9e37065335bceb5f8e1666e287461b75a94eb7d'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def test_count(p,count):
    t=p.read_text();return bool(re.search(r'(?m)^Ran '+str(count)+r' tests? in ',t) and re.search(r'(?m)^OK$',t) and 'FAILED (' not in t)
def matched_manifest(root,entries):
    return type(entries) is dict and bool(entries) and all((root/name).resolve().is_relative_to(root) and (root/name).is_file() and not (root/name).is_symlink() and (root/name).stat().st_size==rec['bytes'] and sha(root/name)==rec['sha256'] for name,rec in entries.items())

def check():
    checks=dict.fromkeys(REQUIRED,False); legacy={}; cal={}; reg={}; live={}; errors=[]
    try:
        # Current original engineering gate re-derives historic evidence from hashes and metadata only.
        a=subprocess.run([PY,'-B',str(REPO/'tools/release_guard.py'),'--repo',str(REPO),'--evidence',str(BASE),'--tests',str(BASE/'workflow-v2-final-validation'),'--study-manifest',str(BASE/'SPY-RISK-01-workflow-v2-inactive-manifest.json')],cwd=REPO,capture_output=True,timeout=60)
        legacy=json.loads(a.stdout); original=load(BASE/'registration-v3-draft/rechecked-v2-release-gate.json')
        checks['engineering_evidence_reverified']=(a.returncode==2 and legacy==original and hashlib.sha256(a.stdout).hexdigest()==EXPECTED_SEAL and legacy.get('current_commit')==EXPECTED_COMMIT and legacy.get('engineering_evidence_valid') is True and legacy.get('engineering_blockers')==[])
        q=legacy.get('minute_data_quarantine',{}); checks['quarantine_exact']=(q==original['minute_data_quarantine'] and q['snapshot_sha256']==BTC_HASH and q['dependent_run_count']==25 and len(set(q['dependent_run_ids']))==25)
        checks['audit_seal_preserved']=checks['engineering_evidence_reverified'] and (REPO/'.quantlab-audit-sealed').is_file() and all(legacy.get(k) is False for k in ('automatic_scouting','prospective_activation_authorized','live_trading_authorized'))
    except Exception as e:errors.append('legacy evidence:'+type(e).__name__)
    try:
        reg=verify_registry.verify();checks['historical_registry_reconciled']=reg['verified'] and reg['historical_count']==39 and reg['dot_count']==38;checks['strict_schema_matches']=reg['schema_sha256']==sha(REPO/'src/quantlab/schemas/hypothesis_batch.schema.json')
    except Exception as e:errors.append('metadata registry:'+type(e).__name__)
    try:
        mf=load(HERE/'worker-freeze.json');worker.check_frozen(Q,mf)
        # Agent manifest is additional evidence; the independent freeze lists every immutable file.
        own=load(Q/'evidence-manifest.json'); own=own.get('files',own)
        checks['queue_source_frozen']=matched_manifest(Q,own)
        anchor=load(HERE/'provisioned-public-anchor.json'); policy=load(Q/'policy.json')
        checks['signed_owner_anchor_bound']=(policy['owner_trust_anchor']==anchor['owner_trust_anchor'] and policy['release_seal_sha256']==anchor['release_seal_sha256']==EXPECTED_SEAL and anchor['activation_signed'] is False and policy['default_paused'] is True)
        for name in ('queue.py','policy.json','registry.json','hypothesis_batch.schema.json','tests/test_queue.py'):
            assert sha(Q/name)==sha(HERE/'independent-queue'/name)
        checks['queue_tests_independently_reproduced']=(test_count(Q/'test.log',22) and (Q/'test.exit').read_text().strip()=='0' and test_count(HERE/'queue-independent-tests.log',22) and test_count(HERE/'integration-worker-test.log',1) and 'two pre-screens, two admissions' in (HERE/'integration-worker-test.log').read_text())
        probe=(HERE/'boundary-tests.log').read_text(); match=re.search(r'actual_OS_probe=(\{[^\n]+\})',probe); observed=json.loads(match[1]) if match else {}
        checks['os_boundary_tests_passed']=(test_count(HERE/'boundary-tests.log',15) and len(observed)>=11 and all(x is True for x in observed.values()))
        checks['source_screening_protocol_ready']=checks['queue_tests_independently_reproduced'] and checks['os_boundary_tests_passed'] and (HERE/'OWNER_APPROVAL_AND_SCOPE.md').is_file() and (Q/'README.md').is_file()
        checks['owner_build_approval_recorded']=(HERE/'OWNER_APPROVAL_AND_SCOPE.md').is_file() and '05:50 EST' in (HERE/'OWNER_APPROVAL_AND_SCOPE.md').read_text()
        live=verify_live_queue.verify(); st=live['status']; checks['worker_entrypoint_verified']=live['actual_paused_worker_verified'] and len(live['blocked_before_input'])>=11
        checks['state_paused_and_empty']=live['real_queue_events_bytes']==0 and st['authorization']=='paused' and st['authorization_record_present'] is False and st['event_count']==0
        checks['no_execution_or_provider_surface']=all(policy[k] is False for k in ('data_access','network_access','execution_access','canonical_import')) and all(st[k] is False for k in ('real_data_access','network_access','execution_access','canonical_import','scouting_performed_by_queue')) and checks['os_boundary_tests_passed']
    except Exception as e:errors.append('isolated queue:'+type(e).__name__)
    try:
        checks['readiness_logic_tests_passed']=test_count(HERE/'readiness-logic-tests.log',5)
        e=load(HERE/'independent-evidence-pins.json')
        required={'readiness-v4/'+name for name in ('verify_readiness.py','readiness_logic.py','test_readiness_logic.py','readiness-logic-tests.log','discovery_worker.py','test_worker_boundary.py','boundary-tests.log','integration_worker_test.py','integration-worker-test.log','queue-independent-tests.log','calendar-independent-tests.log','calendar-independent-mutations.log','verify_registry.py','registry-verification.json','verify_live_queue.py','actual-paused-worker-verification.json','worker-freeze.json','worker-head.json','provisioned-public-anchor.json','OWNER_APPROVAL_AND_SCOPE.md','verify_calendar.py','calendar-verification.json','rechecked-old-release.json')}
        required|={'discovery-v4/evidence-manifest.json','calendar-v4/SPY-RISK-01-v4-inactive-manifest.json'}
        checks['independent_evidence_pins_valid']=set(e)==required and matched_manifest(BASE,e)
    except Exception as exc:errors.append('independent evidence pins:'+type(exc).__name__)
    try:cal=verify_calendar.verify()
    except Exception as e:errors.append('calendar successor:'+type(e).__name__)
    result=decide(checks,legacy,cal)
    result.update({'legacy_release_commit':legacy.get('current_commit'),'legacy_release_sha256':EXPECTED_SEAL if checks['engineering_evidence_reverified'] else None,'btc_quarantine_count':25 if checks['quarantine_exact'] else None,'registry_verification':reg,'actual_worker_verification':live,'calendar_successor':cal,'independent_queue_test_count':22 if checks['queue_tests_independently_reproduced'] else None,'signed_end_to_end_synthetic_test_count':1 if checks['queue_tests_independently_reproduced'] else None,'mac_boundary_test_count':15 if checks['os_boundary_tests_passed'] else None,'readiness_logic_test_count':5 if test_count(HERE/'readiness-logic-tests.log',5) else None,'errors':errors,'admissible_initial_mechanism_families':['seasonality/UTC weekday','other/native venue-local volume availability'],'scope_limitation':'At most one candidate per family in current deployment; actual 39-idea metadata conservatively blocks four other typed families because of historical unknown scopes. No unrestricted browsing or broad unlimited intake; additional mechanisms require reviewed scope/schema and renewed tests.','alpaca_inquiry_sent':False})
    return result
if __name__=='__main__':
    result=check();print(json.dumps(result,indent=2));raise SystemExit(0 if result['independent_discovery_ready'] and result['spy_calendar_successor_approved_and_verified'] else 2)
