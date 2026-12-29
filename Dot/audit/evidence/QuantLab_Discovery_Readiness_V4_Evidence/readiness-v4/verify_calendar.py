import hashlib,json,pathlib,re
HERE=pathlib.Path(__file__).resolve().parent;BASE=HERE.parent;CAL=BASE/'calendar-v4'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    mf=CAL/'SPY-RISK-01-v4-inactive-manifest.json';d=json.loads(mf.read_text())
    assert sha(BASE/'SPY-RISK-01-protocol-snapshot.md')==d['prior_protocol']['sha256']=='3457db27183c24ce60b4f104a0aafaf9c482ee55b259c9746e7d92c21ee0c56d'
    assert sha(BASE/'registration-v3-draft/SPY-RISK-01-v3-draft-inactive-manifest.json')==d['prior_registration_v3_draft_manifest']['sha256']=='71cf70d449fb468b73c56ba47178e4d86351c45cb0cab28f9adfa2ba536b4e50'
    for name,rec in d['synthetic_only_artifacts'].items():
        p=CAL/name;assert p.resolve().parent==CAL and p.is_file() and not p.is_symlink() and p.stat().st_size==rec['bytes'] and sha(p)==rec['sha256']
    assert all(d[k] is None for k in ('register_time','first_decision','first_open','terminal_open','actual_schedule','actual_tzdb_version','actual_chain_head','actual_registration_manifest_hash','actual_provider_entitlements'))
    assert all(not d[k] for k in ('study_lock_evidence','actual_proof_hashes','actual_calendar_source_hashes','actual_annual_certifications','actual_event_receipts','actual_revision_records','actual_market_data_fetched','prospective_activation','study_lock_valid','scouting_authorized','order_authorized','source_entitlement_verified'))
    assert d['untouched_design']=={'bootstrap_draws':10000,'bootstrap_seed':26122026,'boundary_count':121,'cost_bps':5,'drawdown_benefit_min':.05,'growth_difference_min':-.015,'historical_family_size':39,'horizon_months':120,'joint_lower_quantile':.025,'primary_block_months':12,'prospective_family_size':1,'sensitivity_block_months':[6,24],'signal_completed_closes':12,'volatility_comparator_completed_intervals':60,'volatility_ratio_interval':[.85,1.15]}
    assert d['objective_calendar_rule']['no_extension'] is True
    for name in ('calendar_checker.py','test_calendar_checker.py','calendar-mutations.py'):
        assert sha(HERE/'independent-calendar'/name)==sha(CAL/name)
    assert re.search(r'\b12 passed\b',(HERE/'calendar-independent-tests.log').read_text())
    assert 'ALL_PLANTED_DEFECTS_CAUGHT True count 15' in (HERE/'calendar-independent-mutations.log').read_text()
    return {'calendar_successor_verified':True,'calendar_tests_independent':12,'calendar_mutants_independent':15,'successor_sha256':d['successor_protocol_sha256'],'inactive_manifest_sha256':sha(mf),'actual_registration':False,'actual_proof_hashes_present':False,'spy_study_lock_valid':False}
if __name__=='__main__':print(json.dumps(verify(),indent=2))
