from __future__ import annotations

import math
from collections import deque
from typing import Deque

import numpy as np

from app.core.models import (
    ScalingConfig,
    ScalingDecision,
    ScalingDirection,
    ScalingStrategy,
)
from app.scaling.base import BaseScaler, ScalingObservation


class PredictiveScaler(BaseScaler):
    """
    Intelligent predictive auto-scaling controller using Exponential Moving
    Average (EMA) + short-term linear trend forecasting and Little's Law
    concurrency sizing.

    Formula:
        Required Concurrency = (Predicted RPS * Avg Execution Duration_s) + Queue Drain Concurrency
        Required Capacity    = ceil(Required Concurrency / Target Utilization)
    """

    def __init__(self, config: ScalingConfig) -> None:
        super().__init__(config)
        self.rps_history: Deque[float] = deque(maxlen=max(2, config.forecast_window))
        self.ema_rps: float | None = None
        self.low_demand_streak: int = 0

    def update_config(self, config: ScalingConfig) -> None:
        super().update_config(config)
        self.rps_history = deque(self.rps_history, maxlen=max(2, config.forecast_window))

    def reset(self) -> None:
        super().reset()
        self.rps_history.clear()
        self.ema_rps = None
        self.low_demand_streak = 0

    def _forecast_rps(self, current_rps: float) -> tuple[float, float, float]:
        """Return (predicted_rps, ema_rps, trend_slope)."""
        alpha = self.config.ema_alpha
        if self.ema_rps is None:
            self.ema_rps = current_rps
        else:
            self.ema_rps = alpha * current_rps + (1.0 - alpha) * self.ema_rps

        self.rps_history.append(current_rps)

        slope = 0.0
        if len(self.rps_history) >= 2:
            y = np.asarray(self.rps_history, dtype=float)
            x = np.arange(len(y), dtype=float)
            # Linear least-squares slope (RPS change per tick)
            slope = float(np.polyfit(x, y, 1)[0])

        # Project upcoming demand using EMA plus weighted trend
        predicted = self.ema_rps + self.config.trend_weight * slope
        # Also protect against sudden step jumps by considering recent peak when rising rapidly
        if slope > 2.0:
            predicted = max(predicted, current_rps + 0.5 * slope)

        return max(0.0, predicted), self.ema_rps, slope

    def evaluate(self, obs: ScalingObservation) -> ScalingDecision:
        current = obs.current_capacity
        prev_ema = self.ema_rps if self.ema_rps is not None else obs.incoming_rps
        predicted_rps, ema_val, slope = self._forecast_rps(obs.incoming_rps)

        avg_exec_s = max(0.01, obs.avg_execution_ms / 1000.0)
        # Include queued requests so backlog drains promptly
        queue_drain_concurrency = obs.queue_length * avg_exec_s
        required_concurrency = (predicted_rps * avg_exec_s) + queue_drain_concurrency
        raw_required = math.ceil(required_concurrency / self.config.target_utilization)
        required_capacity = max(
            self.config.min_capacity,
            min(self.config.max_capacity, raw_required),
        )

        new_capacity = current
        direction = ScalingDirection.NO_CHANGE
        trigger = "Capacity Aligned with Forecast"
        reason = (
            f"Predicted workload is {predicted_rps:.1f} RPS (EMA {ema_val:.1f}, trend {slope:+.1f}/s). "
            f"Required capacity ({required_capacity} slots for {self.config.target_utilization * 100:.0f}% target utilization) "
            f"matches current capacity ({current} slots)."
        )

        if required_capacity > current:
            self.low_demand_streak = 0
            if current >= self.config.max_capacity:
                trigger = "Max Capacity Reached"
                reason = (
                    f"Predicted workload ({predicted_rps:.1f} RPS) requires {raw_required} slots, "
                    f"but capacity is capped at maximum ({self.config.max_capacity} slots)."
                )
            elif (obs.tick - self.last_scale_up_tick) < self.config.scale_up_cooldown_s:
                rem = self.config.scale_up_cooldown_s - (obs.tick - self.last_scale_up_tick)
                trigger = "Scale-Up Cooldown Active"
                reason = (
                    f"Predicted workload ({predicted_rps:.1f} RPS) indicates {required_capacity} slots needed, "
                    f"waiting {rem}s for scale-up cooldown."
                )
            else:
                new_capacity = required_capacity
                direction = ScalingDirection.SCALE_UP
                self.last_scale_up_tick = obs.tick
                trigger = "EMA Predictive Demand Surge"
                reason = (
                    f"Predicted request rate shifted from {prev_ema:.1f} to {predicted_rps:.1f} RPS "
                    f"(queue: {obs.queue_length}, trend: {slope:+.1f} RPS/s). "
                    f"Controller proactively scaled capacity from {current} to {new_capacity} execution slots "
                    f"to maintain {self.config.target_utilization * 100:.0f}% target utilization."
                )

        elif required_capacity < current and obs.queue_length == 0:
            self.low_demand_streak += 1
            if current <= self.config.min_capacity:
                trigger = "Min Capacity Reached"
                reason = (
                    f"Predicted workload ({predicted_rps:.1f} RPS) needs <= {self.config.min_capacity} slots; "
                    f"capacity held at minimum floor ({self.config.min_capacity} slots)."
                )
            elif self.low_demand_streak < self.config.scale_down_stabilization_ticks:
                needed = self.config.scale_down_stabilization_ticks - self.low_demand_streak
                trigger = "Scale-Down Stabilization Window"
                reason = (
                    f"Predicted workload dropped to {predicted_rps:.1f} RPS (target {required_capacity} slots), "
                    f"observing {needed} more stable tick(s) before scaling down from {current} slots."
                )
            elif (obs.tick - self.last_scale_down_tick) < self.config.scale_down_cooldown_s:
                rem = self.config.scale_down_cooldown_s - (obs.tick - self.last_scale_down_tick)
                trigger = "Scale-Down Cooldown Active"
                reason = (
                    f"Predicted workload ({predicted_rps:.1f} RPS) allows scaling down to {required_capacity} slots, "
                    f"holding {current} slots for {rem}s cooldown."
                )
            else:
                # Gradual scale-down: step down half the excess per event to prevent oscillation
                gap = current - required_capacity
                step = max(1, math.ceil(gap * 0.5))
                new_capacity = max(required_capacity, current - step)
                direction = ScalingDirection.SCALE_DOWN
                self.last_scale_down_tick = obs.tick
                self.low_demand_streak = 0
                trigger = "Stabilized Low Demand"
                reason = (
                    f"Predicted request rate sustained at {predicted_rps:.1f} RPS (target {required_capacity} slots). "
                    f"Controller gradually scaled down capacity from {current} to {new_capacity} slots."
                )
        else:
            self.low_demand_streak = 0

        return ScalingDecision(
            strategy=ScalingStrategy.PREDICTIVE,
            previous_capacity=current,
            new_capacity=new_capacity,
            required_capacity=required_capacity,
            direction=direction,
            predicted_rps=round(predicted_rps, 2),
            actual_rps=round(obs.incoming_rps, 2),
            utilization=round(obs.utilization, 4),
            trigger=trigger,
            reason=reason,
            cooldown_remaining_s=self._cooldown_remaining(obs.tick),
        )
