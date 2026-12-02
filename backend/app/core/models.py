from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, model_validator


class ScalingStrategy(str, Enum):
    REACTIVE = "reactive"
    PREDICTIVE = "predictive"


class WorkloadScenario(str, Enum):
    NORMAL = "normal"
    SUDDEN_SPIKE = "sudden_spike"
    GRADUAL_INCREASE = "gradual_increase"
    BURSTY = "bursty"
    LOW = "low"
    EXTREME_OVERLOAD = "extreme_overload"
    CUSTOM = "custom"


class SimulationStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    STOPPED = "stopped"


class ScalingDirection(str, Enum):
    SCALE_UP = "scale_up"
    SCALE_DOWN = "scale_down"
    NO_CHANGE = "no_change"


class SimulationConfig(BaseModel):
    scenario: WorkloadScenario = WorkloadScenario.SUDDEN_SPIKE
    base_rps: float = Field(default=20.0, ge=0.0, le=5000.0)
    peak_rps: float = Field(default=120.0, ge=0.0, le=10000.0)
    duration_seconds: int = Field(default=60, ge=5, le=600)
    avg_execution_ms: float = Field(default=200.0, ge=10.0, le=10000.0)
    timeout_ms: float = Field(default=2500.0, ge=50.0, le=60000.0)
    max_queue_size: int = Field(default=250, ge=1, le=10000)
    cold_start_ms: float = Field(default=250.0, ge=0.0, le=5000.0)
    memory_mb: int = Field(default=512, ge=128, le=10240)
    seed: Optional[int] = Field(default=42)
    playback_delay_ms: int = Field(default=150, ge=0, le=2000)

    @model_validator(mode="after")
    def validate_thresholds(self) -> "SimulationConfig":
        if self.peak_rps < self.base_rps and self.scenario == WorkloadScenario.CUSTOM:
            # Allow custom downward ramps too, just ensure non-negative
            pass
        return self


class ScalingConfig(BaseModel):
    strategy: ScalingStrategy = ScalingStrategy.PREDICTIVE
    min_capacity: int = Field(default=2, ge=1, le=500)
    max_capacity: int = Field(default=80, ge=1, le=1000)
    initial_capacity: int = Field(default=5, ge=1, le=500)
    target_utilization: float = Field(default=0.70, ge=0.10, le=0.95)
    reactive_upper_threshold: float = Field(default=0.70, ge=0.20, le=0.99)
    reactive_lower_threshold: float = Field(default=0.30, ge=0.01, le=0.70)
    reactive_scale_up_step: int = Field(default=3, ge=1, le=50)
    reactive_scale_down_step: int = Field(default=2, ge=1, le=50)
    scale_up_cooldown_s: int = Field(default=3, ge=0, le=120)
    scale_down_cooldown_s: int = Field(default=6, ge=0, le=120)
    ema_alpha: float = Field(default=0.45, ge=0.05, le=0.95)
    forecast_window: int = Field(default=5, ge=2, le=30)
    trend_weight: float = Field(default=0.75, ge=0.0, le=3.0)
    scale_down_stabilization_ticks: int = Field(default=3, ge=1, le=30)
    provisioned_concurrency_enabled: bool = Field(default=True)

    @model_validator(mode="after")
    def validate_bounds(self) -> "ScalingConfig":
        if self.min_capacity > self.max_capacity:
            raise ValueError("min_capacity cannot exceed max_capacity")
        if self.reactive_lower_threshold >= self.reactive_upper_threshold:
            raise ValueError("reactive_lower_threshold must be less than reactive_upper_threshold")
        if self.initial_capacity < self.min_capacity:
            self.initial_capacity = self.min_capacity
        if self.initial_capacity > self.max_capacity:
            self.initial_capacity = self.max_capacity
        return self


class CostBreakdown(BaseModel):
    is_estimate: bool = True
    currency: str = "USD"
    request_cost: float = 0.0
    compute_cost: float = 0.0
    provisioned_concurrency_cost: float = 0.0
    total_estimated_cost: float = 0.0
    total_gb_seconds: float = 0.0
    memory_mb: int = 512


class MetricPoint(BaseModel):
    tick: int
    sim_time_s: int
    timestamp: str
    incoming_rps: float
    predicted_rps: float
    completed_requests: int
    failed_requests: int
    active_concurrency: float
    available_capacity: int
    required_capacity: int
    queue_length: int
    avg_latency_ms: float
    p95_latency_ms: float
    avg_queue_wait_ms: float
    cold_starts: int
    utilization: float
    estimated_cost_usd: float


class ScalingEvent(BaseModel):
    id: Optional[int] = None
    run_id: Optional[str] = None
    tick: int
    sim_time_s: int
    timestamp: str
    strategy: ScalingStrategy
    previous_capacity: int
    new_capacity: int
    direction: ScalingDirection
    trigger: str
    predicted_workload_rps: float
    actual_workload_rps: float
    utilization: float
    queue_length: int
    reason: str


class ScalingDecision(BaseModel):
    strategy: ScalingStrategy
    previous_capacity: int
    new_capacity: int
    required_capacity: int
    direction: ScalingDirection
    predicted_rps: float
    actual_rps: float
    utilization: float
    trigger: str
    reason: str
    cooldown_remaining_s: int = 0


class MetricsSummary(BaseModel):
    run_id: Optional[str] = None
    mode: str = "LOCAL_SIMULATION"
    status: SimulationStatus = SimulationStatus.IDLE
    strategy: ScalingStrategy = ScalingStrategy.PREDICTIVE
    scenario: WorkloadScenario = WorkloadScenario.SUDDEN_SPIKE
    elapsed_seconds: int = 0
    duration_seconds: int = 60
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    current_rps: float = 0.0
    predicted_rps: float = 0.0
    active_concurrency: float = 0.0
    available_capacity: int = 5
    required_capacity: int = 5
    queue_length: int = 0
    avg_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    avg_queue_wait_ms: float = 0.0
    cold_starts: int = 0
    utilization: float = 0.0
    total_scaling_events: int = 0
    last_scaling_reason: str = "Controller initialized and awaiting workload."
    cost: CostBreakdown = Field(default_factory=CostBreakdown)
    history: List[MetricPoint] = Field(default_factory=list)


class ScalingStatusResponse(BaseModel):
    strategy: ScalingStrategy
    current_capacity: int
    predicted_workload_rps: float
    required_capacity: int
    utilization: float
    cooldown_remaining_s: int
    last_decision_reason: str
    config: ScalingConfig


class ComparisonMetrics(BaseModel):
    strategy: ScalingStrategy
    total_requests: int
    successful_requests: int
    failed_requests: int
    avg_latency_ms: float
    p95_latency_ms: float
    avg_queue_wait_ms: float
    max_queue_length: int
    total_scaling_events: int
    cold_starts: int
    avg_utilization: float
    estimated_cost_usd: float
    timeline: List[MetricPoint] = Field(default_factory=list)
    events: List[ScalingEvent] = Field(default_factory=list)


class ComparisonRequest(BaseModel):
    simulation_config: SimulationConfig = Field(default_factory=SimulationConfig)
    reactive_config: Optional[ScalingConfig] = None
    predictive_config: Optional[ScalingConfig] = None


class ComparisonResult(BaseModel):
    id: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    scenario: WorkloadScenario
    seed: Optional[int]
    duration_seconds: int
    reactive: ComparisonMetrics
    predictive: ComparisonMetrics
    improvements: Dict[str, Optional[float]] = Field(default_factory=dict)
    summary: str = ""
