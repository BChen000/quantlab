from __future__ import annotations

from math import isfinite


def risk_verdict(
    drawdown_benefit: float | None, growth_gap: float | None,
    lower_drawdown: float | None, lower_growth: float | None,
    valid: bool, integrity_reason: str | None = None,
) -> dict[str, str]:
    if not valid:
        return {"verdict": "ungradable", "reason": integrity_reason or "integrity or comparability failed"}
    values = (drawdown_benefit, growth_gap, lower_drawdown, lower_growth)
    if any(v is None or not isfinite(v) for v in values):
        return {"verdict": "ungradable", "reason": integrity_reason or "missing or nonfinite estimates"}
    if drawdown_benefit < .05 or growth_gap < -.015:
        return {"verdict": "miss", "reason": "one or both point-estimate hurdles missed"}
    if lower_drawdown <= .05 or lower_growth <= -.015:
        return {"verdict": "inconclusive", "reason": "one or both joint lower bounds fail to clear the hurdle"}
    return {"verdict": "supports the risk objective", "reason": "both joint lower bounds clear the frozen hurdles"}
