from __future__ import annotations

import uuid
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Deque, List, Optional

import numpy as np

from app.core.models import (
    CostBreakdown,
    MetricPoint,
    MetricsSummary,
    ScalingConfig,
    ScalingDecision,
    ScalingDirection,
    ScalingEvent,
    ScalingStrategy,
    SimulationConfig,
    SimulationStatus,
)
from app.cost.estimator import CostEstimator
from app.scaling.base import BaseScaler, ScalingObservation
from app.scaling.predictive import PredictiveScaler
from app.scaling.reactive import ReactiveScaler
from app.simulator.workload import WorkloadGenerator


@dataclass
class QueuedRequest:
    arrival_time_s: float
    execution_s: float


@dataclass
class ActiveExecution:
    arrival_time_s: float
    start_time_s: float
    finish_time_s: float
    cold_start_ms: float
    execution_s: float


class ServerlessSimulator:
    """
    Discrete-time local serverless simulation engine.

    Models incoming request arrivals, FIFO request buffering, concurrent execution
    slots, cold-start initialization delays, request timeouts, queue overflow drops,
    scaling controller evaluation, and cloud cost estimation.
    """

    SUBSTEPS_PER_SECOND = 10  # 100ms sub-step resolution

    def __init__(
        self,
        sim_config: SimulationConfig,
        scaling_config: ScalingConfig,
        cost_estimator: Optional[CostEstimator] = None,
    ) -> None:
        self.sim_config = sim_config
        self.scaling_config = scaling_config
        self.cost_estimator = cost_estimator or CostEstimator()
        self.reset()

    def _build_scaler(self, config: ScalingConfig) -> BaseScaler:
        if config.strategy == ScalingStrategy.REACTIVE:
            return ReactiveScaler(config)
        return PredictiveScaler(config)

    def reset(
        self,
        sim_config: Optional[SimulationConfig] = None,
        scaling_config: Optional[ScalingConfig] = None,
    ) -> None:
        if sim_config is not None:
            self.sim_config = sim_config
        if scaling_config is not None:
            self.scaling_config = scaling_config

        self.run_id = str(uuid.uuid4())[:8]
        self.start_wall_time = datetime.now(timezone.utc)
        self.status = SimulationStatus.IDLE
        self.tick = 0

        self.workload = WorkloadGenerator(self.sim_config)
        self.scaler = self._build_scaler(self.scaling_config)

        self.available_capacity = max(
            self.scaling_config.min_capacity,
            min(self.scaling_config.max_capacity, self.scaling_config.initial_capacity),
        )
        # Pre-warmed slots if provisioned concurrency is enabled, else start cold on first use
        self.warm_slots = (
            self.available_capacity if self.scaling_config.provisioned_concurrency_enabled else 0
        )

        self.queue: Deque[QueuedRequest] = deque()
        self.active_executions: List[ActiveExecution] = []

        # Cumulative counters
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.total_cold_starts = 0
        self.total_execution_seconds = 0.0
        self.provisioned_slot_seconds = 0.0
        self.all_latencies_ms: List[float] = []
        self.all_queue_waits_ms: List[float] = []

        self.history: List[MetricPoint] = []
        self.events: List[ScalingEvent] = []
        self.last_decision = ScalingDecision(
            strategy=self.scaling_config.strategy,
            previous_capacity=self.available_capacity,
            new_capacity=self.available_capacity,
            required_capacity=self.available_capacity,
            direction=ScalingDirection.NO_CHANGE,
            predicted_rps=0.0,
            actual_rps=0.0,
            utilization=0.0,
            trigger="Initialized",
            reason="Controller initialized and awaiting workload.",
            cooldown_remaining_s=0,
        )

    def update_scaling_config(self, new_config: ScalingConfig) -> None:
        strategy_changed = new_config.strategy != self.scaling_config.strategy
        self.scaling_config = new_config
        if strategy_changed:
            self.scaler = self._build_scaler(new_config)
        else:
            self.scaler.update_config(new_config)
        # Respect new min/max bounds immediately
        self.available_capacity = max(
            new_config.min_capacity,
            min(new_config.max_capacity, self.available_capacity),
        )
        self.warm_slots = min(self.warm_slots, self.available_capacity)

    def step(self) -> MetricPoint:
        """Advance the simulation by 1 simulated second (10 x 100ms sub-steps)."""
        dt = 1.0 / self.SUBSTEPS_PER_SECOND
        substep_arrivals = self.workload.generate_substep_arrivals(
            self.tick, substeps=self.SUBSTEPS_PER_SECOND
        )

        tick_arrivals = 0
        tick_completed = 0
        tick_failed = 0
        tick_cold_starts = 0
        tick_latencies_ms: List[float] = []
        tick_queue_waits_ms: List[float] = []
        concurrency_samples: List[int] = []

        timeout_s = self.sim_config.timeout_ms / 1000.0

        for sub_idx, arrivals in enumerate(substep_arrivals):
            now_s = self.tick + sub_idx * dt

            # 1. Retire finished executions
            still_running: List[ActiveExecution] = []
            for exe in self.active_executions:
                if exe.finish_time_s <= now_s + 1e-9:
                    total_lat_ms = (exe.finish_time_s - exe.arrival_time_s) * 1000.0
                    wait_ms = max(0.0, (exe.start_time_s - exe.arrival_time_s) * 1000.0)
                    if total_lat_ms > self.sim_config.timeout_ms:
                        self.failed_requests += 1
                        tick_failed += 1
                    else:
                        self.successful_requests += 1
                        tick_completed += 1
                        tick_latencies_ms.append(total_lat_ms)
                        tick_queue_waits_ms.append(wait_ms)
                        self.all_latencies_ms.append(total_lat_ms)
                        self.all_queue_waits_ms.append(wait_ms)
                    self.total_execution_seconds += exe.execution_s
                else:
                    still_running.append(exe)
            self.active_executions = still_running

            # 2. Drop queued requests that already exceeded timeout_ms while waiting
            while self.queue and (now_s - self.queue[0].arrival_time_s) >= timeout_s:
                self.queue.popleft()
                self.failed_requests += 1
                tick_failed += 1

            # 3. Enqueue newly arrived requests (or reject if queue is full)
            tick_arrivals += arrivals
            self.total_requests += arrivals
            for _ in range(arrivals):
                if len(self.queue) >= self.sim_config.max_queue_size:
                    self.failed_requests += 1
                    tick_failed += 1
                else:
                    self.queue.append(
                        QueuedRequest(
                            arrival_time_s=now_s,
                            execution_s=self.workload.sample_execution_seconds(),
                        )
                    )

            # 4. Dispatch queued requests onto free execution slots
            free_slots = max(0, self.available_capacity - len(self.active_executions))
            while free_slots > 0 and self.queue:
                req = self.queue.popleft()
                # Check timeout before starting
                if (now_s - req.arrival_time_s) >= timeout_s:
                    self.failed_requests += 1
                    tick_failed += 1
                    continue

                busy_slots = len(self.active_executions)
                cold_ms = 0.0
                if busy_slots >= self.warm_slots:
                    # Slot has not been warmed yet -> incur cold start and warm it
                    cold_ms = self.sim_config.cold_start_ms
                    if cold_ms > 0:
                        tick_cold_starts += 1
                        self.total_cold_starts += 1
                    self.warm_slots = min(self.available_capacity, self.warm_slots + 1)

                finish_s = now_s + (cold_ms / 1000.0) + req.execution_s
                self.active_executions.append(
                    ActiveExecution(
                        arrival_time_s=req.arrival_time_s,
                        start_time_s=now_s,
                        finish_time_s=finish_s,
                        cold_start_ms=cold_ms,
                        execution_s=req.execution_s,
                    )
                )
                free_slots -= 1

            concurrency_samples.append(len(self.active_executions))

        # Accumulate provisioned slot-seconds for cost estimation
        self.provisioned_slot_seconds += float(self.available_capacity) * 1.0

        avg_concurrency = float(np.mean(concurrency_samples)) if concurrency_samples else 0.0
        utilization = min(1.0, avg_concurrency / max(1, self.available_capacity))
        avg_lat = float(np.mean(tick_latencies_ms)) if tick_latencies_ms else 0.0
        p95_lat = float(np.percentile(tick_latencies_ms, 95)) if tick_latencies_ms else 0.0
        avg_wait = float(np.mean(tick_queue_waits_ms)) if tick_queue_waits_ms else 0.0

        # Evaluate auto-scaling controller at the end of the tick
        obs = ScalingObservation(
            tick=self.tick,
            sim_time_s=self.tick + 1,
            incoming_rps=float(tick_arrivals),
            active_concurrency=avg_concurrency,
            current_capacity=self.available_capacity,
            queue_length=len(self.queue),
            avg_execution_ms=self.sim_config.avg_execution_ms,
            utilization=utilization,
        )
        decision = self.scaler.evaluate(obs)
        self.last_decision = decision

        ts = (self.start_wall_time + timedelta(seconds=self.tick + 1)).isoformat()

        if decision.new_capacity != self.available_capacity:
            prev_cap = self.available_capacity
            self.available_capacity = decision.new_capacity
            if self.available_capacity < self.warm_slots:
                self.warm_slots = self.available_capacity
            elif (
                self.scaling_config.provisioned_concurrency_enabled
                and self.scaling_config.strategy == ScalingStrategy.PREDICTIVE
            ):
                # Predictive provisioned concurrency pre-warms scaled-up slots proactively
                self.warm_slots = self.available_capacity

            event = ScalingEvent(
                run_id=self.run_id,
                tick=self.tick,
                sim_time_s=self.tick + 1,
                timestamp=ts,
                strategy=decision.strategy,
                previous_capacity=prev_cap,
                new_capacity=self.available_capacity,
                direction=decision.direction,
                trigger=decision.trigger,
                predicted_workload_rps=decision.predicted_rps,
                actual_workload_rps=decision.actual_rps,
                utilization=decision.utilization,
                queue_length=len(self.queue),
                reason=decision.reason,
            )
            self.events.append(event)

        cost = self.get_cost_breakdown()

        point = MetricPoint(
            tick=self.tick,
            sim_time_s=self.tick + 1,
            timestamp=ts,
            incoming_rps=float(tick_arrivals),
            predicted_rps=decision.predicted_rps,
            completed_requests=tick_completed,
            failed_requests=tick_failed,
            active_concurrency=round(avg_concurrency, 2),
            available_capacity=self.available_capacity,
            required_capacity=decision.required_capacity,
            queue_length=len(self.queue),
            avg_latency_ms=round(avg_lat, 2),
            p95_latency_ms=round(p95_lat, 2),
            avg_queue_wait_ms=round(avg_wait, 2),
            cold_starts=tick_cold_starts,
            utilization=round(utilization, 4),
            estimated_cost_usd=cost.total_estimated_cost,
        )
        self.history.append(point)
        self.tick += 1

        if self.tick >= self.sim_config.duration_seconds:
            self.status = SimulationStatus.COMPLETED

        return point

    def run_to_completion(self) -> MetricsSummary:
        """Synchronously execute all ticks (used for fast strategy comparison & tests)."""
        self.status = SimulationStatus.RUNNING
        while self.tick < self.sim_config.duration_seconds:
            self.step()
        self.status = SimulationStatus.COMPLETED
        return self.get_summary()

    def get_cost_breakdown(self) -> CostBreakdown:
        return self.cost_estimator.calculate(
            total_requests=self.total_requests,
            total_execution_seconds=self.total_execution_seconds,
            provisioned_slot_seconds=self.provisioned_slot_seconds,
            memory_mb=self.sim_config.memory_mb,
            provisioned_concurrency_enabled=self.scaling_config.provisioned_concurrency_enabled,
        )

    def get_summary(self) -> MetricsSummary:
        latest = self.history[-1] if self.history else None
        avg_lat = float(np.mean(self.all_latencies_ms)) if self.all_latencies_ms else 0.0
        p95_lat = float(np.percentile(self.all_latencies_ms, 95)) if self.all_latencies_ms else 0.0
        avg_wait = float(np.mean(self.all_queue_waits_ms)) if self.all_queue_waits_ms else 0.0

        return MetricsSummary(
            run_id=self.run_id,
            mode="LOCAL_SIMULATION",
            status=self.status,
            strategy=self.scaling_config.strategy,
            scenario=self.sim_config.scenario,
            elapsed_seconds=self.tick,
            duration_seconds=self.sim_config.duration_seconds,
            total_requests=self.total_requests,
            successful_requests=self.successful_requests,
            failed_requests=self.failed_requests,
            current_rps=latest.incoming_rps if latest else 0.0,
            predicted_rps=self.last_decision.predicted_rps,
            active_concurrency=latest.active_concurrency if latest else 0.0,
            available_capacity=self.available_capacity,
            required_capacity=self.last_decision.required_capacity,
            queue_length=len(self.queue),
            avg_latency_ms=round(avg_lat, 2),
            p95_latency_ms=round(p95_lat, 2),
            avg_queue_wait_ms=round(avg_wait, 2),
            cold_starts=self.total_cold_starts,
            utilization=latest.utilization if latest else 0.0,
            total_scaling_events=len(self.events),
            last_scaling_reason=self.last_decision.reason,
            cost=self.get_cost_breakdown(),
            history=self.history,
        )
