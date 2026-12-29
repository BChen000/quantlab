from decimal import Decimal as D
import json
from pathlib import Path
out=Path(__file__).resolve().parent
# Distinct N8B descriptive only; original N8 as-of feature eligibility 0.
cur=(D('74480843')/D('.34')+D('205366029')+D('216806326'))/D(1000000)
prior=D('258')
prior_company=D('300.520')-D('231.210')
actual=D('705.784')-D('520.915')
forecast=prior_company*cur/prior
err=abs(actual-forecast)
null_err=abs(actual-prior_company)
report={"N8":{"eligible":0,"attempted":7,"status":"blocked by as-of geographic disclosure and operator map"},"N8B":{"attempted":3,"eligible":1,"excluded":{"2021Q3":"September NTI timely value not verified","2022Q1":"March NTI timely value not verified"},"row":{"quarter":"2021Q4","forecast_asof_public_date_end":"2022-01-27","target_first_release_date":"2022-03-09","state_current_m":str(cur),"state_prior_approx_m":str(prior),"issuer_prior_m":str(prior_company),"forecast_m":str(forecast),"actual_m":str(actual),"abs_error_m":str(err),"seasonal_error_m":str(null_err),"relative_error_reduction":str(1-err/null_err)},"inference":"none: N=1, reopening confound, retrospective descriptive; no returns"}}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
