from __future__ import annotations

from app.core.models import (
    ScalingConfig,
    ScalingDecision,
    ScalingDirection,
    ScalingStrategy,
)
from app.scaling.base import BaseScaler, ScalingObservation


class ReactiveScaler(BaseScaler):
    """
    Traditional threshold-based reactive auto-scaler.

    Scales up by a fixed step when utilization exceeds the upper threshold,
    and scales down when utilization falls below the lower threshold with an
    empty queue, subject to cooldown timers and capacity bounds.
    """

    def __init__(self, config: ScalingConfig) -> None:
        super().__init__(config)

    def evaluate(self, obs: ScalingObservation) -> ScalingDecision:
        current = obs.current_capacity
        # If requests are backing up in the queue while slots are busy, treat utilization as saturated
        effective_util = 1.0 if obs.queue_length > 0 and obs.utilization >= 0.85 else obs.utilization
        up_thresh = self.config.reactive_upper_threshold
        down_thresh = self.config.reactive_lower_threshold

        new_capacity = current
        direction = ScalingDirection.NO_CHANGE
        trigger = "Within Target Thresholds"
        reason = (
            f"Utilization is {effective_util * 100:.1f}% "
            f"(between {down_thresh * 100:.0f}% and {up_thresh * 100:.0f}%). "
            f"Capacity remains at {current} slots."
        )

        if effective_util > up_thresh:
            if current >= self.config.max_capacity:
                trigger = "Max Capacity Reached"
                reason = (
                    f"Utilization ({effective_util * 100:.1f}%) exceeded {up_thresh * 100:.0f}%, "
                    f"but capacity is already at the maximum limit ({self.config.max_capacity} slots)."
                )
            elif (obs.tick - self.last_scale_up_tick) < self.config.scale_up_cooldown_s:
                rem = self.config.scale_up_cooldown_s - (obs.tick - self.last_scale_up_tick)
                trigger = "Scale-Up Cooldown Active"
                reason = (
                    f"Utilization ({effective_util * 100:.1f}%) exceeded {up_thresh * 100:.0f}%, "
                    f"holding at {current} slots due to {rem}s remaining scale-up cooldown."
                )
            else:
                new_capacity = min(
                    self.config.max_capacity,
                    current + self.config.reactive_scale_up_step,
                )
                direction = ScalingDirection.SCALE_UP
                self.last_scale_up_tick = obs.tick
                trigger = f"Utilization > {up_thresh * 100:.0f}% Threshold"
                reason = (
                    f"Observed utilization reached {effective_util * 100:.1f}% "
                    f"(queue: {obs.queue_length}), exceeding {up_thresh * 100:.0f}%. "
                    f"Reactive controller increased capacity from {current} to {new_capacity} slots."
                )

        elif effective_util < down_thresh and obs.queue_length == 0:
            if current <= self.config.min_capacity:
                trigger = "Min Capacity Reached"
                reason = (
                    f"Utilization ({effective_util * 100:.1f}%) is below {down_thresh * 100:.0f}%, "
                    f"but capacity is already at the minimum limit ({self.config.min_capacity} slots)."
                )
            elif (obs.tick - self.last_scale_down_tick) < self.config.scale_down_cooldown_s:
                rem = self.config.scale_down_cooldown_s - (obs.tick - self.last_scale_down_tick)
                trigger = "Scale-Down Cooldown Active"
                reason = (
                    f"Utilization ({effective_util * 100:.1f}%) is below {down_thresh * 100:.0f}%, "
                    f"holding at {current} slots due to {rem}s remaining scale-down cooldown."
                )
            else:
                new_capacity = max(
                    self.config.min_capacity,
                    current - self.config.reactive_scale_down_step,
                )
                direction = ScalingDirection.SCALE_DOWN
                self.last_scale_down_tick = obs.tick
                trigger = f"Utilization < {down_thresh * 100:.0f}% Threshold"
                reason = (
                    f"Observed utilization dropped to {effective_util * 100:.1f}% with empty queue. "
                    f"Reactive controller reduced capacity from {current} to {new_capacity} slots."
                )

        return ScalingDecision(
            strategy=ScalingStrategy.REACTIVE,
            previous_capacity=current,
            new_capacity=new_capacity,
            required_capacity=new_capacity,
            direction=direction,
            predicted_rps=round(obs.incoming_rps, 2),
            actual_rps=round(obs.incoming_rps, 2),
            utilization=round(effective_util, 4),
            trigger=trigger,
            reason=reason,
            cooldown_remaining_s=self._cooldown_remaining(obs.tick),
        )
