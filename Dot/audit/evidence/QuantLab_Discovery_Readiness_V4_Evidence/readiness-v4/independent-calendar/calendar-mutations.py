"""Plant isolated synthetic calendar failures without changing checker/test originals."""
from pathlib import Path
import os,sys,tempfile,subprocess

here=Path(__file__).resolve().parent
source=(here/"calendar_checker.py").read_text()
test=(here/"test_calendar_checker.py").read_text()
cases=[
("false UTC year-round winter offset",[
 ("return canon(datetime.combine(d, time(h, m), ET))","return canon(datetime.combine(d, time(h,m), timezone(timedelta(hours=-5))))")],
 "test_official_three_years_and_dst_and_strict_registration_day"),
("allow same-day registration",[
 ("date.fromisoformat(close) <= local else current","date.fromisoformat(close) < local else current"),
 ("date.fromisoformat(rows[0][1]) <= aware(plan.register_time).astimezone(ET).date():","date.fromisoformat(rows[0][1]) < aware(plan.register_time).astimezone(ET).date():")],
 "test_official_three_years_and_dst_and_strict_registration_day"),
("ignore earlier amended close clock",[
 ("return keys,limits","return keys, [t for t in limits if t.date()!=date(2026,12,30)]")],
 "test_first_open_shift_allowed_only_before_signal_and_no_deadline_extension"),
("accept late objective closure",[
 ("if limits and at>=min(limits):","if False:")],
 "test_objective_closure_of_nonboundary_mark_known_before_original_open"),
("ignore entire affected pair before decision",[
 ("if left != right:","if False:"),
 ("if CLOSED in (o.get(d),n.get(d)):\n            limits.append(aware(clock(day,9,30)))","if CLOSED in (o.get(d),n.get(d)):\n            limits.append(aware(clock(day,9,30)))")],
 "test_first_open_shift_allowed_only_before_signal_and_no_deadline_extension"),
("extend original allocation cutoff after move",[
 ("deadlines[k]=canon(min(aware(deadlines[k]),aware(future[k].clock)))","deadlines[k]=future[k].clock")],
 "test_first_open_shift_allowed_only_before_signal_and_no_deadline_extension"),
("permit late annual certification",[
 ("at>=aware(annual_deadline(year))","at>aware(annual_deadline(year))"),
 ("at>=aware(annual_deadline(e.year))","at>aware(annual_deadline(e.year))")],
 "test_annual_exact_year_coverage_and_immutable_deadline"),
("accept partial annual coverage",[
 ("rows=rows_ok(e.rows,e.year,e.kind==\"annual\")","rows=rows_ok(e.rows,e.year,False)")],
 "test_annual_exact_year_coverage_and_immutable_deadline"),
("accept conflicting predecessor",[
 ("if e.year not in heads or e.supersedes!=heads[e.year]:","if e.year not in heads:")],
 "test_source_lineage_conflicts_and_publication_lookahead_are_rejected"),
("allow future publication evidence",[
 ("if not aware(e.published)<=aware(e.observed)<=at:","if not aware(e.published)<=aware(e.observed):")],
 "test_source_lineage_conflicts_and_publication_lookahead_are_rejected"),
("backdate allocation log past cutoff",[
 ("actual<=observed<=at<cutoff:","actual<=observed<cutoff:")],
 "test_late_allocation_cannot_be_claimed_as_earlier_and_no_next_open_lookahead"),
("allow late core event",[
 ("if not scheduled<=actual<scheduled+MINUTE:","if not scheduled<=actual:")],
 "test_missing_wrong_clock_late_mark_and_processed_revision_fail_closed"),
("accept duplicated event",[
 ("if item is None or r.event_id in existing or not proof_hash(r.proof_sha256):","if item is None or not proof_hash(r.proof_sha256):")],
 "test_missing_wrong_clock_late_mark_and_processed_revision_fail_closed"),
("permit missing final evidence",[
 ("if set(required)!=have:","if False:")],
 "test_missing_wrong_clock_late_mark_and_processed_revision_fail_closed"),
("accept tampered state with valid head string",[
 ("return replay==state","return True")],
 "test_full_synthetic_calendar_receipts_and_tampering"),
]
passed=True
for label,edits,target in cases:
    changed=source
    for before,after in edits:
        if before not in changed:
            raise RuntimeError(f"mutation source drift: {label}")
        changed=changed.replace(before,after,1)
    with tempfile.TemporaryDirectory(prefix="synthetic-mutant-",dir=here) as temp:
        p=Path(temp); (p/"calendar_checker.py").write_text(changed); (p/"test_calendar_checker.py").write_text(test)
        r=subprocess.run([sys.executable,"-m","pytest","-p","no:cacheprovider","-o","addopts=","-q",f"test_calendar_checker.py::{target}"],
                         cwd=temp,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","PYTHONPATH":temp},capture_output=True,text=True)
        rejected=r.returncode==1 and "FAILED " in r.stdout
        print(label,"CAUGHT" if rejected else "NOT CAUGHT",f"exit={r.returncode}")
        if not rejected:
            print(r.stdout,r.stderr)
        passed &= rejected
print("ALL_PLANTED_DEFECTS_CAUGHT",passed,"count",len(cases))
sys.exit(0 if passed else 1)
