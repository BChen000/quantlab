"""Create only the inactive successor's artifact manifest; no actual registration."""
from pathlib import Path
import json,hashlib

here=Path(__file__).resolve().parent
audit=here.parent
def file_record(path):
    b=path.read_bytes()
    return {"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)}
prior=file_record(audit/"SPY-RISK-01-protocol-snapshot.md")
v3=file_record(audit/"registration-v3-draft"/"SPY-RISK-01-v3-draft-inactive-manifest.json")
assert prior["sha256"]=="3457db27183c24ce60b4f104a0aafaf9c482ee55b259c9746e7d92c21ee0c56d"
assert v3["sha256"]=="71cf70d449fb468b73c56ba47178e4d86351c45cb0cab28f9adfa2ba536b4e50"
artifacts={name:file_record(here/name) for name in (
    "SPY-RISK-01-v4-calendar-protocol-successor.md","calendar_checker.py","test_calendar_checker.py",
    "calendar-tests.log","make_inactive_manifest.py","calendar-mutations.py","calendar-mutations.log")}
manifest={
    "status":"approved calendar-policy successor, dated 2026-12-26; INACTIVE; NOT REGISTERED",
    "approval_scope":"objective official calendar revisions before affected frozen deadlines only; no economic, horizon, execution or data permission",
    "prior_protocol":prior,"prior_registration_v3_draft_manifest":v3,
    "successor_protocol_sha256":artifacts["SPY-RISK-01-v4-calendar-protocol-successor.md"]["sha256"],
    "source_page":"https://chatgpt.com/space/page_b1af211d7d20819189defba707d61515",
    "official_calendar_documented_years":[2027,2028,2029],
    "official_calendar_reference":"https://ir.theice.com/press/news-details/2026/NYSE-Group-Announces-2027-2028-and-2029-Holiday-and-Early-Closings-Calendar/default.aspx",
    "auction_clock_source":"https://www.nyse.com/trade/auctions",
    "untouched_design":{"historical_family_size":39,"prospective_family_size":1,"horizon_months":120,"boundary_count":121,
                        "signal_completed_closes":12,"volatility_comparator_completed_intervals":60,"cost_bps":5,
                        "drawdown_benefit_min":0.05,"growth_difference_min":-0.015,"volatility_ratio_interval":[0.85,1.15],
                        "bootstrap_seed":26122026,"bootstrap_draws":10000,"primary_block_months":12,
                        "sensitivity_block_months":[6,24],"joint_lower_quantile":0.025},
    "objective_calendar_rule":{"timezone":"America/New_York","regular_core_open":"09:30","regular_core_close":"16:00",
                               "early_core_close":"13:00","allocation_record_cutoff":"09:29",
                               "unconfirmed_future_year_deadline":"December 1 prior calendar year, 00:00 ET, strictly before",
                               "initial_past_deadline_years":"authenticated full official dates by actual registration required",
                               "revision_receipt":"strictly before earliest original/current/new affected event/cutoff and before prior affected decision/mark processing",
                               "no_extension":True,"late_missing_conflict":"ungradable; retain immutable reason"},
    "register_time":None,"first_decision":None,"first_open":None,"terminal_open":None,
    "frozen_first_scored_month_id":None,"frozen_last_scored_month_id":None,"frozen_boundary_month_ids":[],
    "frozen_scored_month_ids":[],"actual_tzdb_version":None,"actual_schedule":None,
    "actual_calendar_version_hash":None,"actual_calendar_source_hashes":[],"actual_annual_certifications":[],
    "actual_revision_records":[],"actual_event_receipts":[],"actual_chain_head":None,
    "actual_registration_manifest_hash":None,"actual_provider_entitlements":None,
    "study_lock_evidence":{},"actual_proof_hashes":{},"production_integration_verified":False,
    "source_entitlement_verified":False,"actual_market_data_fetched":False,"prospective_activation":False,
    "study_lock_valid":False,"scouting_authorized":False,"order_authorized":False,
    "synthetic_only_artifacts":artifacts,
}
(here/"SPY-RISK-01-v4-inactive-manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("Preserved original and v3 manifest hashes; inactive successor artifact manifest written; actual proof fields remain empty.")
