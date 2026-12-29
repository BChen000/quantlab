"""Independent discovery gate calculation; no market data or execution capability."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any

# The original combined gate stays untouched; the separate discovery gate excludes SPY-specific prerequisites.
REQUIRED=('engineering_evidence_reverified','quarantine_exact','audit_seal_preserved','historical_registry_reconciled','strict_schema_matches','queue_source_frozen','signed_owner_anchor_bound','queue_tests_independently_reproduced','os_boundary_tests_passed','worker_entrypoint_verified','state_paused_and_empty','source_screening_protocol_ready','no_execution_or_provider_surface','owner_build_approval_recorded','readiness_logic_tests_passed','independent_evidence_pins_valid')

def decide(checks:dict[str,bool],legacy:dict[str,Any],calendar:dict[str,Any])->dict[str,Any]:
    blockers=[k for k in REQUIRED if checks.get(k) is not True]
    if legacy.get('engineering_evidence_valid') is not True and 'engineering_evidence_reverified' not in blockers:
        blockers.append('engineering_evidence_reverified')
    # Independent discovery readiness is a capability flag, not permission to scout or to run an experiment.
    ready=not blockers
    return {'independent_discovery_ready':ready,'independent_discovery_blockers':blockers,
        'legacy_engineering_evidence_valid':legacy.get('engineering_evidence_valid') is True,
        'legacy_spy_study_lock_valid':legacy.get('study_lock_valid') is True,
        'legacy_combined_scouting_prerequisites_met':legacy.get('scouting_prerequisites_met') is True,
        'spy_calendar_successor_approved_and_verified':calendar.get('calendar_successor_verified') is True,
        'scouting_authorized':False,'scouting_started':False,'canonical_intake_authorized':False,
        'data_fetch_authorized':False,'experiment_execution_authorized':False,'prospective_activation_authorized':False,'broker_connection_authorized':False,'live_trading_authorized':False,
        'scope':'Restricted metadata-only, signed source review, native disjoint daily-or-longer spot markets; no open-web unrestricted search, no outcome fields, no protected/unknown exposure.',
        'checks':checks}
