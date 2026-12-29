"""Synthetic-only NYSE Arca calendar revision checker. No I/O, data or activation."""
from __future__ import annotations

from calendar import monthrange
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
import json
from types import MappingProxyType
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
UTC = timezone.utc
DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)
MONTHS = 120
OFFICIAL_SOURCE = "https://ir.theice.com/press/news-details/2026/NYSE-Group-Announces-2027-2028-and-2029-Holiday-and-Early-Closings-Calendar/default.aspx"
AUCTION_SOURCE = "https://www.nyse.com/trade/auctions"
OFFICIAL = {
    2027: ("01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24", "11-26"),
    2028: ("01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25", "07-03 11-24"),
    2029: ("01-01 01-15 02-19 03-30 05-28 06-19 07-04 09-03 11-22 12-25", "07-03 11-23 12-24"),
}
CLOSED, EARLY, REGULAR = "closed", "early_13", "regular_16"


class CalendarFailure(ValueError):
    pass


def digest(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def proof_hash(s: str) -> bool:
    return isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdef" for c in s) and s != "0" * 64


def aware(s: str) -> datetime:
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if t.tzinfo is None or t.utcoffset() is None:
            raise ValueError()
        return t.astimezone(UTC)
    except (AttributeError, TypeError, ValueError):
        raise CalendarFailure("missing or non-timezone-aware timestamp")


def canon(t: datetime) -> str:
    if t.tzinfo is None:
        raise CalendarFailure("naive timestamp")
    return t.astimezone(UTC).isoformat()


def clock(d: date, h: int, m: int = 0) -> str:
    return canon(datetime.combine(d, time(h, m), ET))


def annual_deadline(year: int) -> str:
    return clock(date(year - 1, 12, 1), 0)


def _nth(y, m, w, n):
    d = date(y, m, 1)
    return d + timedelta(days=(w - d.weekday()) % 7 + 7 * (n - 1))


def _last(y, m, w):
    d = date(y, m, monthrange(y, m)[1])
    return d - timedelta(days=(d.weekday() - w) % 7)


def _observed(d):
    return d - DAY if d.weekday() == 5 else d + DAY if d.weekday() == 6 else d


def _easter(y):
    a = y % 19
    b, c = divmod(y, 100); d, e = divmod(b, 4); f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451
    mm, dd = divmod(h + l - 7 * m + 114, 31)
    return date(y, mm, dd + 1)


def year_days(y: int) -> tuple[date, ...]:
    first, last = date(y, 1, 1), date(y + 1, 1, 1)
    return tuple(first + i * DAY for i in range((last - first).days))


def projection(y: int) -> tuple[tuple[str, str], ...]:
    d0 = date(y, 1, 1)
    holidays = ({_observed(d0)} if d0.weekday() != 5 else set()) | {
        _nth(y, 1, 0, 3), _nth(y, 2, 0, 3), _easter(y)-2*DAY, _last(y, 5, 0),
        _observed(date(y, 6, 19)), _observed(date(y, 7, 4)), _nth(y, 9, 0, 1),
        _nth(y, 11, 3, 4), _observed(date(y, 12, 25)),
    }
    early = {date(y, 7, 3), _nth(y, 11, 3, 4)+DAY, date(y, 12, 24)}
    return tuple((str(d), CLOSED if d.weekday() >= 5 or d in holidays else EARLY if d in early else REGULAR)
                 for d in year_days(y))


def official_year(y: int) -> tuple[tuple[str,str], ...]:
    if y not in OFFICIAL:
        raise CalendarFailure("no official source facts embedded for this year")
    h, e = map(str.split, OFFICIAL[y])
    return tuple((str(d), CLOSED if d.weekday() >= 5 or d.strftime("%m-%d") in h
                  else EARLY if d.strftime("%m-%d") in e else REGULAR) for d in year_days(y))


def shift_month(month: str, n: int) -> str:
    y, m = map(int, month.split("-"))
    yy, mm = divmod(y*12 + m - 1 + n, 12)
    return f"{yy:04d}-{mm+1:02d}"


@lru_cache(maxsize=32)
def boundaries(days: tuple[tuple[str,str], ...], ids: tuple[str,...]):
    opens = tuple(d for d, kind in days if kind != CLOSED)
    lookup = dict(days)
    result = []
    for m in ids:
        month_sessions = [d for d in opens if d[:7] == m]
        next_month = shift_month(m, 1)
        next_sessions = [d for d in opens if d[:7] == next_month]
        if not month_sessions or not next_sessions:
            raise CalendarFailure("missing entire boundary month or no first open in immutable next month")
        close, opening = month_sessions[-1], next_sessions[0]
        cdate, odate = date.fromisoformat(close), date.fromisoformat(opening)
        result.append((m, close, opening, clock(cdate, 13 if lookup[close] == EARLY else 16),
                       clock(odate, 9, 29), clock(odate, 9, 30)))
    if len(result) != MONTHS + 1 or any(a[2] >= b[2] for a,b in zip(result,result[1:])):
        raise CalendarFailure("120 complete months and 121 strictly ordered opening boundaries required")
    return tuple(result)


@dataclass(frozen=True)
class Plan:
    register_time: str
    tzdb: str
    month_ids: tuple[str,...]
    scored_month_ids: tuple[str,...]
    original: tuple[tuple[str,str], ...]
    first_year: int
    last_year: int
    known: tuple[tuple[int,str], ...]

    @property
    def hash(self): return digest(asdict(self))


def rows_ok(rows, year: int, full: bool) -> tuple[tuple[str,str], ...]:
    try:
        out = tuple(sorted((str(date.fromisoformat(d)), kind) for d,kind in rows))
        if len(set(d for d,_ in out)) != len(out) or not out:
            raise ValueError()
        if any(date.fromisoformat(d).year != year or kind not in (CLOSED,EARLY,REGULAR)
               or (date.fromisoformat(d).weekday() >= 5 and kind != CLOSED) for d,kind in out):
            raise ValueError()
        if full and tuple(d for d,_ in out) != tuple(map(str,year_days(year))):
            raise ValueError()
        return out
    except (TypeError, ValueError):
        raise CalendarFailure("invalid, conflicting, missing, duplicated or out-of-year calendar dates")


def synthetic_plan(registration: str, tzdb: str, initial: dict[int,tuple[tuple[tuple[str,str],...],str]]) -> Plan:
    registered = aware(registration)
    if not tzdb or not isinstance(tzdb, str):
        raise CalendarFailure("timezone database version must be pinned")
    local = registered.astimezone(ET).date()
    y = local.year
    current = local.strftime("%Y-%m")
    def year(y):
        if y not in initial:
            return official_year(y) if y in OFFICIAL else projection(y)
        rows, evidence = initial[y]
        if not proof_hash(evidence):
            raise CalendarFailure("missing base official calendar evidence hash")
        verified=rows_ok(rows,y,True)
        if y in OFFICIAL and verified != official_year(y):
            raise CalendarFailure("initial official calendar conflicts with embedded published facts; dated revision required")
        return verified
    close = max(d for d,s in year(y) if d[:7] == current and s != CLOSED)
    first = shift_month(current,1) if date.fromisoformat(close) <= local else current
    ids = tuple(shift_month(first,n) for n in range(MONTHS+1))
    scored = tuple(shift_month(first,n) for n in range(1, MONTHS+1))
    first_year, last_year = int(first[:4]), int(shift_month(ids[-1],1)[:4])
    original = tuple(r for yy in range(first_year,last_year+1) for r in year(yy))
    known = tuple(sorted((yy,initial[yy][1]) for yy in initial if first_year <= yy <= last_year))
    # Years already at/past their deadline at lock need a verified full calendar at lock,
    # not a historical claim of having recorded it before registration existed.
    if any(aware(annual_deadline(yy)) <= registered and yy not in dict(known)
           for yy in range(first_year,last_year+1)):
        raise CalendarFailure("initial required year not officially confirmed by registration")
    plan = Plan(canon(registered),tzdb,ids,scored,original,first_year,last_year,known)
    verify_shape(plan, original)
    return plan


def verify_shape(plan: Plan, schedule):
    if len(plan.month_ids) != 121 or len(plan.scored_month_ids) != 120:
        raise CalendarFailure("fixed horizon length changed")
    if plan.month_ids != tuple(shift_month(plan.month_ids[0],n) for n in range(121)):
        raise CalendarFailure("boundary month IDs changed")
    if plan.scored_month_ids != tuple(shift_month(plan.month_ids[0],n) for n in range(1,121)):
        raise CalendarFailure("score month IDs changed")
    rows = boundaries(schedule,plan.month_ids)
    if date.fromisoformat(rows[0][1]) <= aware(plan.register_time).astimezone(ET).date():
        raise CalendarFailure("revised first signal is not strictly after registration date")
    if rows[0][2][:7] != plan.scored_month_ids[0] or rows[-1][2][:7] != shift_month(plan.scored_month_ids[-1],1):
        raise CalendarFailure("first or terminal opening left its frozen calendar month")
    return rows


@dataclass(frozen=True)
class Event:
    id: str
    day: str
    clock: str
    kind: str


@lru_cache(maxsize=32)
def expected(schedule, ids):
    b = boundaries(schedule,ids)
    result = {}
    for m,cd,od,c,deadline,o in b[:-1]:
        result["signal:"+m] = Event("signal:"+m,cd,c,"signal")
        result["allocation:"+m] = Event("allocation:"+m,od,deadline,"allocation")
    # Terminal month-end still fixes the boundary, but is not a new trading signal.
    m,cd,od,c,deadline,o = b[-1]
    result["terminal_boundary"] = Event("terminal_boundary",cd,c,"boundary")
    result["terminal"] = Event("terminal",od,o,"terminal")
    for d,s in schedule:
        if b[0][2] <= d <= b[-1][2] and s != CLOSED:
            result["mark:"+d] = Event("mark:"+d,d,clock(date.fromisoformat(d),9,30),"mark")
    return MappingProxyType(result)


@dataclass(frozen=True)
class Evidence:
    id: str
    source_url: str
    source_version: str
    published: str
    observed: str
    recorded: str
    raw_sha256: str
    year: int
    kind: str
    rows: tuple[tuple[str,str], ...]
    supersedes: str | None = None


@dataclass(frozen=True)
class Receipt:
    event_id: str
    scheduled_at: str
    actual_at: str
    observed_at: str
    proof_sha256: str


@dataclass(frozen=True)
class Record:
    payload: str
    previous: str
    status: str
    recorded_at: str
    schedule_before: str
    schedule_after: str
    reason: str | None
    hash: str


@dataclass(frozen=True)
class State:
    plan_hash: str
    schedule: tuple[tuple[str,str], ...]
    year_heads: tuple[tuple[int,str], ...]
    effective_deadlines: tuple[tuple[str,str], ...]
    records: tuple[Record,...] = ()
    receipts: tuple[Receipt,...] = ()
    versions: tuple[tuple[str,str,str],...] = ()
    invalid: str | None = None

    @property
    def head(self): return self.records[-1].hash if self.records else self.plan_hash


def start(plan: Plan) -> State:
    verify_shape(plan, plan.original)
    events = expected(plan.original,plan.month_ids)
    deadlines = tuple(sorted((k,v.clock) for k,v in events.items() if v.kind == "allocation"))
    return State(plan.hash,plan.original,plan.known,deadlines)


def _record(state: State, when: str, payload: dict, status: str, reason: str | None, **change) -> State:
    before = digest(state.schedule)
    new = replace(state,**change)
    serial = json.dumps(payload,sort_keys=True,separators=(",",":"))
    fields = dict(payload=serial,previous=state.head,status=status,recorded_at=when,schedule_before=before,
                  schedule_after=digest(new.schedule),reason=reason)
    rec = Record(**fields,hash=digest(fields))
    return replace(new,records=state.records+(rec,))


def _check_state(plan: Plan,state: State,when: str):
    if state.plan_hash != plan.hash:
        raise CalendarFailure("state does not belong to pinned plan")
    if state.invalid:
        raise CalendarFailure("study already ungradable: "+state.invalid)
    at = aware(when)
    previous = aware(state.records[-1].recorded_at) if state.records else aware(plan.register_time)
    if at < previous:
        raise CalendarFailure("recorded time goes backwards")
    for year in range(plan.first_year,plan.last_year+1):
        if year not in dict(state.year_heads) and at>=aware(annual_deadline(year)):
            raise CalendarFailure(f"annual official calendar missed immutable December 1 cutoff for {year}")
    return at


def _reject(state,when,payload,exc,registered):
    if state.invalid:
        return state
    # Keep a rejected payload even if its own timestamp is malformed/backdated.
    try:
        stamp = canon(aware(when))
        previous = state.records[-1].recorded_at if state.records else registered
        if aware(stamp) < aware(previous):
            stamp = previous
    except CalendarFailure:
        stamp = state.records[-1].recorded_at if state.records else registered
    return _record(state,stamp,payload,"rejected",str(exc),invalid=str(exc))


def _official_url(s):
    u = urlsplit(s)
    return u.scheme == "https" and u.hostname in ("www.nyse.com","nyse.com","ir.theice.com","www.theice.com","theice.com") and not u.username and not u.password


def _affected(plan,old,new):
    a,b,base = expected(old,plan.month_ids),expected(new,plan.month_ids),expected(plan.original,plan.month_ids)
    keys = {k for k in set(a)|set(b) if a.get(k) != b.get(k)}
    limits = []
    # A changed close/open pair cannot be edited after its signal, even if
    # the old opening itself is still in the future.
    old_boundaries=boundaries(old,plan.month_ids)
    new_boundaries=boundaries(new,plan.month_ids)
    base_boundaries=boundaries(plan.original,plan.month_ids)
    for i,(left,right,original) in enumerate(zip(old_boundaries,new_boundaries,base_boundaries)):
        if left != right:
            limits += [aware(row[j]) for row in (left,right,original) for j in (3,4,5)]
            if i==MONTHS:
                keys.update(("terminal_boundary","terminal"))
            else:
                keys.update(("signal:"+left[0],"allocation:"+left[0]))
    for k in keys:
        limits += [aware(x[k].clock) for x in (a,b,base) if k in x]
    # Early closing clock alone may change a non-boundary day's official session
    # without changing its opening mark. The close itself cannot be changed retrospectively.
    o,n,p = dict(old),dict(new),dict(plan.original)
    lo,hi=plan.month_ids[0]+"-01",shift_month(plan.month_ids[-1],1)+"-31"
    for d in set(o)|set(n):
        if not lo<=d<=hi or o.get(d)==n.get(d): continue
        day=date.fromisoformat(d)
        if CLOSED in (o.get(d),n.get(d)):
            limits.append(aware(clock(day,9,30)))
        else:
            limits += [aware(clock(day,13 if x.get(d)==EARLY else 16))
                       for x in (o,n,p) if x.get(d)!=CLOSED]
    return keys,limits


def revise(plan: Plan,state: State,e: Evidence) -> State:
    payload={"evidence":asdict(e)}
    try:
        at=_check_state(plan,state,e.recorded)
        if not e.id or not e.source_version or not _official_url(e.source_url) or not proof_hash(e.raw_sha256):
            raise CalendarFailure("missing official exchange URL, source version or evidence hash")
        if not aware(e.published)<=aware(e.observed)<=at:
            raise CalendarFailure("publication, observation and record chronology invalid")
        if not plan.first_year<=e.year<=plan.last_year or e.kind not in ("annual","revision"):
            raise CalendarFailure("calendar revision outside registered year scope or invalid type")
        identity=(e.source_url,e.source_version)
        fingerprint=digest(asdict(e))
        seen={(u,v):f for u,v,f in state.versions}
        if identity in seen:
            if seen[identity]==fingerprint:
                return state
            raise CalendarFailure("conflicting evidence for immutable source version")
        heads=dict(state.year_heads)
        if e.kind=="annual":
            if e.year in heads:
                raise CalendarFailure("year already confirmed; use an explicit successor revision")
            if at>=aware(annual_deadline(e.year)):
                raise CalendarFailure("annual official calendar missed immutable December 1 cutoff")
            if e.supersedes is not None:
                raise CalendarFailure("first annual calendar cannot claim a predecessor evidence hash")
        else:
            if e.year not in heads or e.supersedes!=heads[e.year]:
                raise CalendarFailure("unknown/conflicting official calendar lineage; full annual evidence required first")
        rows=rows_ok(e.rows,e.year,e.kind=="annual")
        old=dict(state.schedule)
        new=tuple(sorted((old|dict(rows)).items()))
        verify_shape(plan,new)
        keys,limits=_affected(plan,state.schedule,new)
        prior={r.event_id for r in state.receipts}
        if keys & prior:
            raise CalendarFailure("revision touches an already recorded decision or mark")
        deadlines=dict(state.effective_deadlines)
        limits += [aware(deadlines[k]) for k in keys if k in deadlines]
        if limits and at>=min(limits):
            raise CalendarFailure("official revision received/recorded after earliest affected original or amended clock")
        # A processed scored mark establishes a one-way frontier, even for missing
        # dates that a later source would try to insert.
        frontier=max((expected(state.schedule,plan.month_ids)[r.event_id].day
                      for r in state.receipts if r.event_id.startswith("mark:")),default="")
        if any((old[d]!=s and d<=frontier) for d,s in rows if d in old):
            raise CalendarFailure("calendar revision after affected scored data processing")
        future=expected(new,plan.month_ids)
        for k in deadlines:
            if k in future:
                deadlines[k]=canon(min(aware(deadlines[k]),aware(future[k].clock)))
        heads[e.year]=e.raw_sha256
        return _record(state,canon(at),payload,"accepted",None,schedule=new,
                       year_heads=tuple(sorted(heads.items())),effective_deadlines=tuple(sorted(deadlines.items())),
                       versions=state.versions+((identity[0],identity[1],fingerprint),))
    except CalendarFailure as exc:
        return _reject(state,e.recorded,payload,exc,plan.register_time)


def record_events(plan: Plan,state: State,receipts: tuple[Receipt,...],when: str) -> State:
    payload={"receipts":[asdict(r) for r in receipts],"attempted_at":when}
    try:
        at=_check_state(plan,state,when)
        known=expected(state.schedule,plan.month_ids)
        existing={r.event_id:r for r in state.receipts}
        previous=aware(plan.register_time)
        if state.receipts: previous=aware(state.receipts[-1].observed_at)
        for r in receipts:
            item=known.get(r.event_id)
            if item is None or r.event_id in existing or not proof_hash(r.proof_sha256):
                raise CalendarFailure("unknown, duplicate or missing-proof event")
            if int(item.day[:4]) not in dict(state.year_heads):
                raise CalendarFailure("required event has no timely official annual calendar confirmation")
            if aware(r.scheduled_at)!=aware(item.clock):
                raise CalendarFailure("event receipted against incorrect frozen calendar clock")
            actual,observed=aware(r.actual_at),aware(r.observed_at)
            if not previous<=observed<=at or actual>observed or actual<aware(plan.register_time):
                raise CalendarFailure("future, backdated or nonmonotonic event receipt")
            if item.kind=="allocation":
                m=r.event_id.removeprefix("allocation:")
                signal=existing.get("signal:"+m)
                cutoff=aware(dict(state.effective_deadlines)[r.event_id])
                if signal is None or not aware(signal.observed_at)<=actual<=observed<=at<cutoff:
                    raise CalendarFailure("allocation requires observed signal and strict original/amended cutoff")
                if any(ev.kind=="mark" and aware(ev.clock)<actual and key not in existing for key,ev in known.items()):
                    raise CalendarFailure("earlier required daily opening mark missing before allocation")
            else:
                scheduled=aware(item.clock)
                if not scheduled<=actual<scheduled+MINUTE:
                    raise CalendarFailure("missing or late scheduled core event; no later trade/session substitute")
            existing[r.event_id]=r
            previous=observed
        return _record(state,canon(at),payload,"accepted",None,receipts=tuple(existing.values()))
    except CalendarFailure as exc:
        return _reject(state,when,payload,exc,plan.register_time)


def check_chain(plan: Plan,state: State,pinned_head: str) -> bool:
    if state.plan_hash!=plan.hash or state.head!=pinned_head:
        return False
    try:
        replay=start(plan)
        for record in state.records:
            p=json.loads(record.payload)
            if "evidence" in p:
                fields=p["evidence"]
                fields["rows"]=tuple(map(tuple,fields["rows"]))
                replay=revise(plan,replay,Evidence(**fields))
            elif "receipts" in p:
                replay=record_events(plan,replay,tuple(Receipt(**r) for r in p["receipts"]),p["attempted_at"])
            elif p.get("complete_calendar_check") is True:
                replay=finalize(plan,replay,p["attempted_at"])
            else:
                return False
            if not replay.records or replay.records[-1]!=record:
                return False
        return replay==state
    except (CalendarFailure,TypeError,ValueError,KeyError,AttributeError):
        return False


def finalize(plan: Plan,state: State,when: str) -> State:
    payload={"complete_calendar_check":True,"attempted_at":when}
    try:
        at=_check_state(plan,state,when)
        verify_shape(plan,state.schedule)
        required=expected(state.schedule,plan.month_ids)
        have={r.event_id for r in state.receipts}
        if set(required)!=have:
            raise CalendarFailure(f"missing required event evidence ({len(set(required)-have)} events); no skipped/replacement mark")
        if at<max(aware(v.clock) for v in required.values()):
            raise CalendarFailure("terminal opening has not happened")
        if any(y not in dict(state.year_heads) for y in {int(e.day[:4]) for e in required.values()}):
            raise CalendarFailure("unverified annual calendar coverage")
        return _record(state,canon(at),payload,"accepted",None)
    except CalendarFailure as exc:
        return _reject(state,when,payload,exc,plan.register_time)
