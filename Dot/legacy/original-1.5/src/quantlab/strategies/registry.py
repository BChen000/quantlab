from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
from jsonschema import Draft202012Validator

from ..data.market import MarketData
from .daily_rules import (
    channel_breakout,
    density_breakout,
    density_breakout_latest,
    density_levels_shifted,
    down_streak,
    horizon_timing,
    level_event_hold,
    opening_low_rebound,
    opening_range,
    persistence_switch,
)
from .panel_rules import residual_momentum
from .rules import fixed_mix, moving_average_timing

Decide = Callable[[MarketData, dict[str, Any]], np.ndarray]


@dataclass(frozen=True)
class StrategyDefinition:
    key: str
    decide: Decide
    parameter_schema: dict[str, Any]
    definition: str
    latest: Decide | None = None
    decides: str = "monthly"

    def validate(self, params: dict[str, Any]) -> None:
        problems = [e.message for e in Draft202012Validator(self.parameter_schema).iter_errors(params)]
        if problems:
            raise ValueError(f"{self.key}: {'; '.join(problems)}")

    def normalise(self, params: dict[str, Any]) -> dict[str, Any]:
        self.validate(params)
        defaults = {
            name: rule["default"]
            for name, rule in self.parameter_schema["properties"].items()
            if "default" in rule
        }
        return {**defaults, **params}


STRATEGIES: dict[str, StrategyDefinition] = {
    "ma_timing": StrategyDefinition(
        key="ma_timing",
        decide=moving_average_timing,
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "required": ["lookback_months"],
            "properties": {
                "lookback_months": {"type": "integer", "minimum": 2, "maximum": 60},
                "signal_price": {"enum": ["total_return", "price"], "default": "total_return"},
                "offset_days": {"type": "integer", "minimum": 0, "maximum": 18, "default": 0},
            },
        },
        definition=(
            "Let P_m be the index at the close of the last session of month m. "
            "Hold the asset over the next month if P_m > (1/L) * sum_{i=0}^{L-1} P_{m-i}, "
            "otherwise hold Treasury bills."
        ),
    ),
    "fixed_mix": StrategyDefinition(
        key="fixed_mix",
        decide=fixed_mix,
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "required": ["weights"],
            "properties": {
                "weights": {
                    "type": "array",
                    "minItems": 1,
                    "items": {"type": "number", "minimum": 0},
                },
                "offset_days": {"type": "integer", "minimum": 0, "maximum": 18, "default": 0},
            },
        },
        definition="Rebalance to constant weights at every month end; the remainder earns T-bills.",
    ),
    "opening_low": StrategyDefinition(
        key="opening_low",
        decide=opening_low_rebound,
        decides="daily",
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "sessions": {"type": "integer", "minimum": 2, "maximum": 60, "default": 5},
                "low_rule": {"enum": ["prior_opens", "prior_lows", "none"], "default": "prior_opens"},
            },
        },
        definition=(
            "On day d, hold the asset for the next period if O_d is strictly below the lowest open "
            "(prior_opens) or lowest low (prior_lows) of the n-1 sessions before d, and C_d < O_d. "
            "Otherwise hold Treasury bills. Decided again every day. With low_rule none, only C_d < O_d counts."
        ),
    ),
    "down_streak": StrategyDefinition(
        key="down_streak",
        decide=down_streak,
        decides="daily",
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {"length": {"type": "integer", "minimum": 0, "maximum": 20, "default": 3}},
        },
        definition=(
            "On day d, hold the asset for the next period if C_d < C_{d-1} < ... < C_{d-n}, "
            "otherwise hold Treasury bills. n = 0 holds every period. Decided again every day."
        ),
    ),
    "horizon_timing": StrategyDefinition(
        key="horizon_timing",
        decide=horizon_timing,
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "horizon_months": {"type": "integer", "minimum": 1, "maximum": 24, "default": 1},
                "mode": {"enum": ["learned", "momentum", "reversal"], "default": "learned"},
                "minimum_pairs": {"type": "integer", "minimum": 12, "maximum": 600, "default": 60},
            },
        },
        definition=(
            "At each month end m let r_m(h) be the log total return over the last h months. Fit "
            "r_{k+h}(h) = a + b r_k(h) by least squares on every pair already complete at m. Hold the "
            "asset over the next month if b * r_m(h) > 0, otherwise Treasury bills. The momentum and "
            "reversal modes fix the sign of b at +1 and -1."
        ),
    ),
    "density_breakout": StrategyDefinition(
        key="density_breakout",
        decide=density_breakout,
        latest=density_breakout_latest,
        decides="daily",
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "lookback_days": {"type": "integer", "minimum": 30, "maximum": 1500, "default": 365},
                "range_multiple": {"type": "number", "exclusiveMinimum": 0, "maximum": 20, "default": 3.0},
                "prominence": {"type": "number", "exclusiveMinimum": 0, "maximum": 1, "default": 0.25},
                "bandwidth": {"enum": ["scaled", "absolute"], "default": "scaled"},
                "oldest_weight": {"type": "number", "minimum": 0, "maximum": 1, "default": 1.0},
            },
        },
        definition=(
            "On day d, build a Gaussian kernel density of the log closes of the L days before d, on 200 "
            "grid points from their lowest to highest. The bandwidth is k times the mean log true range "
            "of those days, multiplied by their standard deviation when scaled. Keep peaks whose "
            "prominence is at least p times the highest density. Hold the asset after the close crosses "
            "above a peak, and Treasury bills after it crosses below one, until the opposite crossing."
        ),
    ),
    "density_levels_shifted": StrategyDefinition(
        key="density_levels_shifted",
        decide=density_levels_shifted,
        decides="daily",
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "required": ["level_shift"],
            "properties": {
                "lookback_days": {"type": "integer", "minimum": 30, "maximum": 1500, "default": 365},
                "range_multiple": {"type": "number", "exclusiveMinimum": 0, "maximum": 20, "default": 3.0},
                "prominence": {"type": "number", "exclusiveMinimum": 0, "maximum": 1, "default": 0.25},
                "bandwidth": {"enum": ["scaled", "absolute"], "default": "scaled"},
                "oldest_weight": {"type": "number", "minimum": 0, "maximum": 1, "default": 1.0},
                "level_shift": {"type": "integer", "minimum": 0, "maximum": 199},
            },
        },
        definition=(
            "A placebo for density_breakout. Every day's peaks are moved up by s of the 200 grid points, "
            "wrapping from the top of the price range to the bottom. The number of levels, their spacing "
            "and how slowly they move are kept. Their link to where prices spent time is broken."
        ),
    ),
    "opening_range": StrategyDefinition(
        key="opening_range",
        decide=opening_range,
        decides="session",
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "required": ["session"],
            "properties": {
                "session": {"enum": ["utc", "new_york"]},
                "range_minutes": {"type": "integer", "minimum": 5, "maximum": 120, "default": 15},
                "entry": {"enum": ["close_confirm", "stop_order"], "default": "close_confirm"},
                "target_multiple": {"type": "number", "exclusiveMinimum": 0, "maximum": 20, "default": 1.5},
                "exit": {"enum": ["session_end", "stop_or_target"], "default": "session_end"},
                "max_entries": {"type": "integer", "minimum": 1, "maximum": 20, "default": 1},
                "filter": {"enum": ["none", "relative_volume", "trend", "narrow_range"], "default": "none"},
                "daily_risk": {"type": "number", "exclusiveMinimum": 0, "maximum": 1, "default": 0.01},
                "entry_wait": {"type": "integer", "minimum": 1, "maximum": 240, "default": 15},
            },
        },
        definition=(
            "H and L are the highest and lowest price of the first n minutes of the session. Buy after a "
            "minute that opens at or below H and closes above it (close_confirm), or with a resting buy "
            "stop one cent above H (stop_order), only before noon in the session's own time. Stop at L. "
            "Target E + m(E - L), where E is the average price paid. With session_end the rest is sold from "
            "five minutes before the session ends. The amount bought risks at most daily_risk of the "
            "capital between the signal price and L, split over max_entries, and never uses borrowing. "
            "If a minute touches both the stop and the target, the stop counts."
        ),
    ),
    "level_event_hold": StrategyDefinition(
        key="level_event_hold",
        decide=level_event_hold,
        decides="daily",
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "required": ["event"],
            "properties": {
                "event": {"enum": ["crossing", "failed_approach"]},
                "hold_days": {"type": "integer", "minimum": 1, "maximum": 90, "default": 7},
                "lookback_days": {"type": "integer", "minimum": 30, "maximum": 1500, "default": 365},
                "range_multiple": {"type": "number", "exclusiveMinimum": 0, "maximum": 20, "default": 3.0},
                "prominence": {"type": "number", "exclusiveMinimum": 0, "maximum": 1, "default": 0.25},
                "bandwidth": {"enum": ["scaled", "absolute"], "default": "scaled"},
                "oldest_weight": {"type": "number", "minimum": 0, "maximum": 1, "default": 1.0},
            },
        },
        definition=(
            "The levels are the peaks of density_breakout, known the day before. A crossing is a close on "
            "the other side of a level than the previous close. A failed approach is a day whose high or low "
            "reaches a level while the close stays on the side it came from. Days with a crossing are not "
            "failed approaches, and days that fail in both directions are left out. Hold the asset for h days "
            "after an event from below, starting at the next day's trade. A new event starts the count again."
        ),
    ),
    "persistence_switch": StrategyDefinition(
        key="persistence_switch",
        decide=persistence_switch,
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "required": ["filter"],
            "properties": {
                "filter": {"enum": ["hurst", "autocorrelation", "always_momentum", "always_reversal"]},
                "window_days": {"type": "integer", "minimum": 64, "maximum": 2048, "default": 256},
                "horizon_months": {"type": "integer", "minimum": 1, "maximum": 24, "default": 1},
            },
        },
        definition=(
            "At each month end, measure persistence over the last W daily log returns. hurst: the slope of the "
            "log rescaled range on block sizes 8, 16, 32 and so on up to W/2, less the slope that pure noise "
            "would give (Anis and Lloyd), plus 0.5; persistent if above 0.5. autocorrelation: the lag-one "
            "autocorrelation plus 1/W; persistent if above 0. When persistent, hold the asset over the next "
            "month if its return over the last h months was positive. When not, hold it if that return was "
            "not positive. Otherwise hold cash. The always versions fix the answer."
        ),
    ),
    "residual_momentum": StrategyDefinition(
        key="residual_momentum",
        decide=residual_momentum,
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "score": {"enum": ["residual", "plain", "scaled"], "default": "residual"},
                "direction": {"enum": ["momentum", "reversal"], "default": "momentum"},
                "window_months": {"type": "integer", "minimum": 24, "maximum": 240, "default": 60},
                "components": {"type": "integer", "minimum": 0, "maximum": 20, "default": 3},
                "formation_months": {"type": "integer", "minimum": 3, "maximum": 24, "default": 12},
                "skip_months": {"type": "integer", "minimum": 0, "maximum": 3, "default": 1},
                "picks": {"type": "integer", "minimum": 1, "maximum": 30, "default": 3},
            },
        },
        definition=(
            "At each month end take the last W monthly returns of every asset, subtract each asset's mean and "
            "divide by its standard deviation. Remove the first k principal components of that window. The "
            "residual score is the sum of what is left over months m-F+1 to m-s, divided by its standard "
            "deviation. The plain score is the sum of log returns over the same months, and the scaled score "
            "divides it by their standard deviation. Hold the n assets with the highest score (momentum) or "
            "lowest score (reversal) in equal parts for the next month."
        ),
    ),
    "channel_breakout": StrategyDefinition(
        key="channel_breakout",
        decide=channel_breakout,
        decides="daily",
        parameter_schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {"days": {"type": "integer", "minimum": 2, "maximum": 400, "default": 20}},
        },
        definition=(
            "Hold the asset after a close above the highest of the previous n closes, and Treasury "
            "bills after a close below the lowest of them, until the opposite break."
        ),
    ),
}


def get_strategy(key: str) -> StrategyDefinition:
    if key not in STRATEGIES:
        raise KeyError(f"No strategy named {key}. Available: {sorted(STRATEGIES)}.")
    return STRATEGIES[key]
