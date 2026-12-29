"""Planning-only NYSE Arca regular-session calendar projection; no data, activation or network."""
from datetime import date, timedelta, datetime, timezone, time
from calendar import monthrange
from zoneinfo import ZoneInfo
import json
from pathlib import Path
ET = ZoneInfo('America/New_York')
D = timedelta(days=1)
SOURCE = 'https://ir.theice.com/press/news-details/2026/NYSE-Group-Announces-2027-2028-and-2029-Holiday-and-Early-Closings-Calendar/default.aspx'
AUCTION_SOURCE = 'https://www.nyse.com/trade/auctions'

def nth(y,m,w,n):
    d=date(y,m,1); return d+timedelta(days=(w-d.weekday())%7+7*(n-1))
def last(y,m,w):
    d=date(y,m,monthrange(y,m)[1]); return d-timedelta(days=(d.weekday()-w)%7)
def observed(d):
    return d-D if d.weekday()==5 else d+D if d.weekday()==6 else d
def easter(y):
    a=y%19; b,c=divmod(y,100); d,e=divmod(b,4); f=(b+8)//25; g=(b-f+1)//3
    h=(19*a+b-d-g+15)%30; i,k=divmod(c,4); l=(32+2*e+2*i-h-k)%7; m=(a+11*h+22*l)//451
    month,day=divmod(h+l-7*m+114,31); return date(y,month,day+1)
def holidays(y):
    n=date(y,1,1)
    return ({observed(n)} if n.weekday()!=5 else set()) | {nth(y,1,0,3),nth(y,2,0,3),easter(y)-2*D,last(y,5,0),observed(date(y,6,19)),observed(date(y,7,4)),nth(y,9,0,1),nth(y,11,3,4),observed(date(y,12,25))}
def session(d):return d.weekday()<5 and d not in holidays(d.year)
def early(y):return {d for d in (date(y,7,3),nth(y,11,3,4)+D,date(y,12,24)) if session(d)}
def month_end(y,m):
    d=date(y,m,monthrange(y,m)[1]);
    while not session(d):d-=D
    return d
def next_session(d):
    d+=D
    while not session(d): d+=D
    return d
def mshift(y,m,n):
    y,m=divmod(y*12+m-1+n,12);return y,m+1
def clock(d,t):return datetime.combine(d,t,ET).astimezone(timezone.utc).isoformat()
# ICE 22 Dec 2026 official publication enumerates these dates. No market prices are involved.
EXPECTED={2027:('01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24','11-26'),2028:('01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25','07-03 11-24'),2029:('01-01 01-15 02-19 03-30 05-28 06-19 07-04 09-03 11-22 12-25','07-03 11-23 12-24')}
def validate():
    for y,(hs,es) in EXPECTED.items():
        assert {d.strftime('%m-%d') for d in holidays(y)}==set(hs.split()),y
        assert {d.strftime('%m-%d') for d in early(y)}==set(es.split()),y
    assert month_end(2026,12)==date(2026,12,31)
    assert next_session(date(2026,12,31))==date(2027,1,4)
    assert date(2027,12,31) not in holidays(2027) # Saturday New Year not shifted back
    assert clock(date(2027,1,4),time(9,30)).endswith('14:30:00+00:00')
    assert clock(date(2027,7,6),time(9,30)).endswith('13:30:00+00:00')
def plan(hypothetical_local_date):
    y,m=hypothetical_local_date.year,hypothetical_local_date.month
    if month_end(y,m)<=hypothetical_local_date:y,m=mshift(y,m,1)
    boundaries=[]
    for n in range(121):
        yy,mm=mshift(y,m,n); close=month_end(yy,mm); opening=next_session(close)
        boundaries.append({'index':n,'month_end':str(close),'opening':str(opening),'closing_clock_utc':clock(close,time(13 if close in early(close.year) else 16)), 'opening_clock_utc':clock(opening,time(9,30)),'allocation_record_deadline_utc':clock(opening,time(9,29)), 'close_calendar_status':'official_holiday_calendar_base' if close.year<=2029 else 'projection_only','opening_calendar_status':'official_holiday_calendar_base' if opening.year<=2029 else 'projection_only'})
    start=date.fromisoformat(boundaries[0]['opening']); end=date.fromisoformat(boundaries[-1]['opening']); sessions=[];d=start
    while d<=end:
        if session(d):sessions.append({'date':str(d),'open_utc':clock(d,time(9,30)), 'close_utc':clock(d,time(13 if d in early(d.year) else 16)), 'status':'official_holiday_calendar_base' if d.year<=2029 else 'projection_only'})
        d+=D
    assert len(boundaries)==121 and all(a['opening']<b['opening'] for a,b in zip(boundaries,boundaries[1:]))
    assert (end.year-start.year)*12+end.month-start.month==120
    assert sessions[0]['date']==str(start) and sessions[-1]['date']==str(end)
    return {'status':'ILLUSTRATIVE ONLY; NOT REGISTERED; no real data accessed; no authority to activate', 'hypothetical_registration_NY_local_date':str(hypothetical_local_date),'real_registration_time':None,'sources':[SOURCE,AUCTION_SOURCE], 'future_calendar_rule_pending_user_approval':'Freeze deterministic projected dates, log published calendar revisions before their effective date; invalidate if any required session or boundary differs unless a dated prospectively approved successor before activation expressly handles revisions. Never extend, restart, substitute, or move based on results.', 'known_official_calendar_through':2029, 'clock_note':'9:29 ET is a proposed conservative simulation recording cutoff, not an order. Early hours/overnight excluded. UTC conversion uses local installed IANA timezone rules and must be pinned before real registration. No future official schedule inferred.', 'official_year_checks':list(EXPECTED), 'scored_months':120,'first_open':str(start),'terminal_open':str(end),'boundaries':boundaries,'scheduled_open_marks':sessions}
if __name__=='__main__':
    validate(); result=plan(date(2026,12,26)); end=plan(date(2026,12,31)); assert end['boundaries'][0]['month_end']=='2027-01-29'
    Path(__file__).with_name('illustrative-calendar-not-registration.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS: 3 official holiday/early-close years; boundary equality, DST and strict registration-day tests; 121 boundaries;',len(result['scheduled_open_marks']),'projected marks;',result['first_open'],result['terminal_open'])
