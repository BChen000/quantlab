from dataclasses import replace
from datetime import date, timedelta

import pytest

from calendar_checker import (
    AUCTION_SOURCE, CLOSED, EARLY, REGULAR, OFFICIAL, CalendarFailure, Evidence, Receipt,
    annual_deadline, aware, boundaries, canon, check_chain, clock, digest, expected, finalize,
    official_year, projection, record_events, revise, start, synthetic_plan,
)

REG="2026-12-26T15:00:00+00:00"
TZDB="synthetic-pinned-IANA"
HASH=lambda s: digest({"fixture":s})


def fixture(full=False, registration=REG):
    years=range(2026,2038 if full else 2030)
    initial={y: (official_year(y) if y in OFFICIAL else projection(y),HASH(y)) for y in years}
    return synthetic_plan(registration,TZDB,initial)


def evidence(state, day, status, when, *, kind="revision", label="r", **changes):
    year=int(day[:4])
    payload=dict(id=label,source_url=AUCTION_SOURCE,source_version=label,published=when,observed=when,recorded=when,
                 raw_sha256=HASH(label),year=year,kind=kind,rows=((day,status),),supersedes=dict(state.year_heads).get(year))
    payload.update(changes)
    return Evidence(**payload)


def receipt(plan,state,event_id,actual=None,observed=None):
    e=expected(state.schedule,plan.month_ids)[event_id]
    at=aware(e.clock)
    if e.kind=="allocation":
        at=aware(dict(state.effective_deadlines)[event_id])-timedelta(minutes=2)
    actual=actual or canon(at)
    observed=observed or canon(aware(actual)+timedelta(seconds=10))
    return Receipt(event_id,e.clock,actual,observed,HASH(event_id))


def test_official_three_years_and_dst_and_strict_registration_day():
    for year,(holidays,early) in OFFICIAL.items():
        assert projection(year)==official_year(year)
        known=dict(official_year(year))
        assert all(known[f"{year}-{d}"]==CLOSED for d in holidays.split())
        assert all(known[f"{year}-{d}"]==EARLY for d in early.split())
    p=fixture()
    b=boundaries(p.original,p.month_ids)
    assert len(b)==121 and len(p.scored_month_ids)==120
    assert p.scored_month_ids[0]=="2027-01" and p.scored_month_ids[-1]=="2036-12"
    assert b[0][1:3]==("2026-12-31","2027-01-04")
    assert b[-1][2]=="2037-01-02"
    assert clock(date(2027,1,4),9,30)=="2027-01-04T14:30:00+00:00"
    assert clock(date(2027,7,6),9,30)=="2027-07-06T13:30:00+00:00"
    assert clock(date(2027,3,12),9,30)=="2027-03-12T14:30:00+00:00"
    assert clock(date(2027,3,15),9,30)=="2027-03-15T13:30:00+00:00"
    assert clock(date(2027,11,5),9,30)=="2027-11-05T13:30:00+00:00"
    assert clock(date(2027,11,8),9,30)=="2027-11-08T14:30:00+00:00"
    assert boundaries(fixture(registration="2026-12-31T15:00:00+00:00").original,
                      fixture(registration="2026-12-31T15:00:00+00:00").month_ids)[0][1]=="2027-01-29"
    with pytest.raises(CalendarFailure,match="not officially confirmed"):
        synthetic_plan(REG,TZDB,{})
    with pytest.raises(CalendarFailure,match="timezone"):
        synthetic_plan("2026-12-26T15:00:00",TZDB,{})


def test_new_early_close_changes_only_signal_clock_and_future_horizon_fixed():
    p=fixture(); s=start(p)
    e=evidence(s,"2027-08-31",EARLY,"2027-08-30T10:00:00+00:00")
    new=revise(p,s,e)
    assert not new.invalid
    old=expected(s.schedule,p.month_ids)
    amended=expected(new.schedule,p.month_ids)
    assert old["signal:2027-08"].clock=="2027-08-31T20:00:00+00:00"
    assert amended["signal:2027-08"].clock=="2027-08-31T17:00:00+00:00"
    assert old["allocation:2027-08"]==amended["allocation:2027-08"]
    assert dict(new.effective_deadlines)==dict(s.effective_deadlines)
    assert check_chain(p,new,new.head)
    assert digest(s.schedule)!=digest(new.schedule)


def test_unchanged_published_dates_do_not_revise_past_events():
    p=fixture(); s=start(p)
    e=evidence(s,"2027-11-26",EARLY,"2027-11-27T00:00:00+00:00")
    new=revise(p,s,e)
    assert not new.invalid
    assert s.schedule==new.schedule and new.records[-1].schedule_before==new.records[-1].schedule_after
    assert new.head!=s.head and check_chain(p,new,new.head)
    assert revise(p,new,e)==new


def test_objective_closure_of_nonboundary_mark_known_before_original_open():
    p=fixture(); s=start(p)
    good=revise(p,s,evidence(s,"2027-01-06",CLOSED,"2027-01-05T22:00:00+00:00"))
    assert not good.invalid
    assert "mark:2027-01-06" not in expected(good.schedule,p.month_ids)
    assert "mark:2027-01-06" in expected(s.schedule,p.month_ids)
    late=revise(p,s,evidence(s,"2027-01-06",CLOSED,"2027-01-06T14:30:00+00:00"))
    assert late.invalid and "earliest affected" in late.invalid
    assert late.schedule==s.schedule and late.records[-1].status=="rejected"
    assert check_chain(p,late,late.head)


def test_first_open_shift_allowed_only_before_signal_and_no_deadline_extension():
    p=fixture(); s=start(p)
    amended=revise(p,s,evidence(s,"2027-01-04",CLOSED,"2026-12-29T19:00:00+00:00"))
    assert not amended.invalid
    b=boundaries(amended.schedule,p.month_ids)
    assert b[0][2]=="2027-01-05" and b[-1][2]=="2037-01-02"
    assert p.scored_month_ids[0]=="2027-01" and p.scored_month_ids[-1]=="2036-12"
    assert dict(amended.effective_deadlines)["allocation:2026-12"]=="2027-01-04T14:29:00+00:00"
    after=revise(p,s,evidence(s,"2027-01-04",CLOSED,"2026-12-31T21:01:00+00:00"))
    assert after.invalid and after.schedule==s.schedule
    # Late claim that Dec 31 is a closure cannot use Dec 30's already-past close.
    after=revise(p,s,evidence(s,"2026-12-31",CLOSED,"2026-12-30T21:01:00+00:00"))
    assert after.invalid and "earliest" in after.invalid
    assert check_chain(p,after,after.head)


def test_month_end_allocation_cannot_move_after_immutable_record():
    p=fixture(); s=start(p)
    signal=receipt(p,s,"signal:2026-12")
    s=record_events(p,s,(signal,),signal.observed_at)
    a=receipt(p,s,"allocation:2026-12")
    s=record_events(p,s,(a,),a.observed_at)
    assert not s.invalid
    failed=revise(p,s,evidence(s,"2027-01-04",CLOSED,"2027-01-04T14:28:00+00:00"))
    assert failed.invalid and "already recorded" in failed.invalid
    assert failed.receipts==s.receipts and failed.schedule==s.schedule


def test_entire_month_cannot_be_removed_and_no_horizon_extension():
    p=fixture(); s=start(p)
    days=tuple((d,CLOSED) for d,status in s.schedule if d.startswith("2027-01"))
    bad=revise(p,s,evidence(s,"2027-01-04",CLOSED,"2026-12-29T18:00:00+00:00",rows=days))
    assert bad.invalid and "month" in bad.invalid
    assert bad.schedule==s.schedule


def test_annual_exact_year_coverage_and_immutable_deadline():
    p=fixture(); s=start(p)
    annual=projection(2030)
    complete=evidence(s,"2030-01-01",CLOSED,"2029-11-30T22:00:00+00:00",kind="annual",rows=annual,supersedes=None)
    good=revise(p,s,complete)
    assert not good.invalid and dict(good.year_heads)[2030]==complete.raw_sha256
    late=replace(complete,published=annual_deadline(2030),observed=annual_deadline(2030),recorded=annual_deadline(2030))
    fail=revise(p,s,late)
    assert fail.invalid and "December 1" in fail.invalid
    fail=revise(p,s,replace(complete,rows=annual[:-1]))
    assert fail.invalid and "missing" in fail.invalid
    fail=revise(p,s,replace(complete,rows=annual+annual[:1]))
    assert fail.invalid
    # A documented ad hoc change after annual deadline is allowed for a future
    # daily mark, only once this calendar year has been confirmed on time.
    changed=revise(p,good,evidence(good,"2030-01-08",CLOSED,"2030-01-07T20:00:00+00:00",label="ad-hoc"))
    assert not changed.invalid and dict(changed.schedule)["2030-01-08"]==CLOSED


def test_source_lineage_conflicts_and_publication_lookahead_are_rejected():
    p=fixture(); s=start(p)
    e=evidence(s,"2027-01-06",CLOSED,"2026-12-29T10:00:00+00:00")
    good=revise(p,s,e)
    assert not good.invalid
    bad=revise(p,good,replace(e,rows=(("2027-01-06",EARLY),)))
    assert bad.invalid and "conflicting evidence" in bad.invalid
    bad=revise(p,s,replace(e,supersedes=HASH("not predecessor")))
    assert bad.invalid and "lineage" in bad.invalid
    bad=revise(p,s,replace(e,source_url="https://nyse.com.evil.invalid/"))
    assert bad.invalid and "official" in bad.invalid
    bad=revise(p,s,replace(e,observed="2026-12-30T10:00:00+00:00"))
    assert bad.invalid and "chronology" in bad.invalid
    bad=revise(p,s,replace(e,recorded="2026-12-20T10:00:00+00:00",observed="2026-12-20T10:00:00+00:00",published="2026-12-20T10:00:00+00:00"))
    assert bad.invalid and check_chain(p,bad,bad.head)


def test_late_allocation_cannot_be_claimed_as_earlier_and_no_next_open_lookahead():
    p=fixture(); s=start(p)
    sig=receipt(p,s,"signal:2026-12")
    s=record_events(p,s,(sig,),sig.observed_at)
    allocation=receipt(p,s,"allocation:2026-12")
    bad=record_events(p,s,(allocation,),"2027-01-04T14:29:00+00:00")
    assert bad.invalid and "strict" in bad.invalid
    bad=record_events(p,s,(replace(allocation,actual_at="2027-01-04T14:30:00+00:00",
                              observed_at="2027-01-04T14:30:01+00:00"),),"2027-01-04T14:30:01+00:00")
    assert bad.invalid
    bad=record_events(p,start(p),(allocation,),allocation.observed_at)
    assert bad.invalid and "observed signal" in bad.invalid
    bad=record_events(p,start(p),(sig,),"2026-12-31T20:00:00+00:00")
    assert bad.invalid and "future" in bad.invalid


def test_missing_wrong_clock_late_mark_and_processed_revision_fail_closed():
    p=fixture(); s=start(p)
    m=receipt(p,s,"mark:2027-01-06")
    wrong=replace(m,scheduled_at="2027-01-06T13:30:00+00:00")
    assert record_events(p,s,(wrong,),m.observed_at).invalid
    late=replace(m,actual_at="2027-01-06T14:31:00+00:00",
                 observed_at="2027-01-06T14:31:30+00:00")
    assert "late" in record_events(p,s,(late,),late.observed_at).invalid
    good=record_events(p,s,(m,),m.observed_at)
    duplicate=record_events(p,good,(m,),m.observed_at)
    assert duplicate.invalid and "duplicate" in duplicate.invalid
    bad=revise(p,good,evidence(good,"2027-01-06",CLOSED,"2027-01-06T14:31:00+00:00"))
    assert bad.invalid and "recorded" in bad.invalid
    unseen=record_events(p,s,(m,),m.observed_at)
    bad=finalize(p,unseen,"2027-01-06T14:32:00+00:00")
    assert bad.invalid and "missing required" in bad.invalid
    assert check_chain(p,bad,bad.head)


def test_full_synthetic_calendar_receipts_and_tampering():
    p=fixture(full=True); s=start(p)
    es=expected(s.schedule,p.month_ids)
    receipts=sorted((receipt(p,s,k) for k in es),key=lambda r:aware(r.observed_at))
    batch=[]
    for r in receipts:
        batch.append(r)
        if r.event_id.startswith("allocation:"):
            s=record_events(p,s,tuple(batch),r.observed_at); batch=[]
            assert not s.invalid,s.invalid
    if batch: s=record_events(p,s,tuple(batch),batch[-1].observed_at)
    done=finalize(p,s,batch[-1].observed_at)
    assert not done.invalid,done.invalid
    assert len([r for r in done.receipts if r.event_id.startswith("allocation:")])==120
    assert len([r for r in done.receipts if r.event_id.startswith("mark:")])==2512
    assert check_chain(p,done,done.head)
    assert not check_chain(p,replace(done,receipts=done.receipts[:-1]),done.head)
    assert not check_chain(p,replace(done,effective_deadlines=()),done.head)
    assert not check_chain(p,done,HASH("wrong externally pinned head"))
