from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.models import ScalingConfig, ScalingDecision


@dataclass
class ScalingObservation:
    tick: int
    sim_time_s: int
    incoming_rps: float
    active_concurrency: float
    current_capacity: int
    queue_length: int
    avg_execution_ms: float
    utilization: float


class BaseScaler(ABC):
    """Abstract base class for serverless auto-scaling controllers."""

    def __init__(self, config: ScalingConfig) -> None:
        self.config = config
        self.last_scale_up_tick: int = -10_000
        self.last_scale_down_tick: int = -10_000

    def update_config(self, config: ScalingConfig) -> None:
        self.config = config

    def reset(self) -> None:
        self.last_scale_up_tick = -10_000
        self.last_scale_down_tick = -10_000

    def _cooldown_remaining(self, tick: int) -> int:
        up_rem = max(0, self.config.scale_up_cooldown_s - (tick - self.last_scale_up_tick))
        down_rem = max(0, self.config.scale_down_cooldown_s - (tick - self.last_scale_down_tick))
        return max(up_rem, down_rem)

    @abstractmethod
    def evaluate(self, obs: ScalingObservation) -> ScalingDecision:
        """Compute the scaling decision for the current simulation tick."""
        raise NotImplementedError
