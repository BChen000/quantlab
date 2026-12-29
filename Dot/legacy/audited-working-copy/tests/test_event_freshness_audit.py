import numpy as np
from quantlab.data.minutes import MinuteData
from quantlab.event_study import event_mark_freshness


def test_event_endpoint_freshness_counts_union_and_never_imputes_missing_coverage():
    dates=np.arange("2000-01-01","2000-01-06",dtype="datetime64[D]")
    size=len(dates)*1440
    price=np.full(size,10.)
    volume=np.ones(size)
    volume[1445]=0
    volume[3*1440+5]=0
    first=int(dates[0].astype(int))*1440
    minutes=MinuteData(first,price,price,price,price,volume)
    events=np.array([0,1,2])
    got=event_mark_freshness(dates,events,1,minutes)
    assert got["event_count"]==3
    assert got["events_with_carried_endpoint"]==3
    assert got["carried_start_marks"]==2 and got["carried_end_marks"]==1
    assert event_mark_freshness(dates,events,1,None)["events_with_carried_endpoint"] is None
