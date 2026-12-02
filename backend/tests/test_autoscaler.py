from __future__ import annotations

import math
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.models import (
    ComparisonRequest,
    ScalingConfig,
    ScalingDirection,
    ScalingStrategy,
    SimulationConfig,
    SimulationStatus,
    WorkloadScenario,
)
from app.cost.estimator import CostEstimator
from app.main import create_app
from app.metrics.comparison import run_strategy_comparison
from app.scaling.base import ScalingObservation
from app.scaling.predictive import PredictiveScaler
from app.scaling.reactive import ReactiveScaler
from app.simulator.engine import ServerlessSimulator
from app.simulator.workload import WorkloadGenerator


def test_reactive_scale_up_and_cooldown() -> None:
    cfg = ScalingConfig(
        strategy=ScalingStrategy.REACTIVE,
        min_capacity=2,
        max_capacity=20,
        reactive_upper_threshold=0.70,
        reactive_lower_threshold=0.30,
        reactive_scale_up_step=3,
        scale_up_cooldown_s=3,
    )
    scaler = ReactiveScaler(cfg)

    # Tick 0: High utilization -> scale up by 3 (5 -> 8)
    dec1 = scaler.evaluate(
        ScalingObservation(
            tick=0,
            sim_time_s=1,
            incoming_rps=40,
            active_concurrency=4.5,
            current_capacity=5,
            queue_length=2,
            avg_execution_ms=200,
            utilization=0.90,
        )
    )
    assert dec1.direction == ScalingDirection.SCALE_UP
    assert dec1.new_capacity == 8

    # Tick 1: Still high utilization, but within 3s cooldown -> no change
    dec2 = scaler.evaluate(
        ScalingObservation(
            tick=1,
            sim_time_s=2,
            incoming_rps=45,
            active_concurrency=7.5,
            current_capacity=8,
            queue_length=4,
            avg_execution_ms=200,
            utilization=0.94,
        )
    )
    assert dec2.direction == ScalingDirection.NO_CHANGE
    assert dec2.new_capacity == 8
    assert "Cooldown" in dec2.trigger

    # Tick 3: Cooldown elapsed -> scale up again
    dec3 = scaler.evaluate(
        ScalingObservation(
            tick=3,
            sim_time_s=4,
            incoming_rps=50,
            active_concurrency=7.6,
            current_capacity=8,
            queue_length=5,
            avg_execution_ms=200,
            utilization=0.95,
        )
    )
    assert dec3.direction == ScalingDirection.SCALE_UP
    assert dec3.new_capacity == 11


def test_reactive_scale_down_and_min_max_limits() -> None:
    cfg = ScalingConfig(
        strategy=ScalingStrategy.REACTIVE,
        min_capacity=2,
        max_capacity=10,
        reactive_scale_down_step=2,
        scale_down_cooldown_s=2,
    )
    scaler = ReactiveScaler(cfg)

    # At max capacity -> cannot scale up further
    at_max = scaler.evaluate(
        ScalingObservation(
            tick=0,
            sim_time_s=1,
            incoming_rps=100,
            active_concurrency=10.0,
            current_capacity=10,
            queue_length=15,
            avg_execution_ms=200,
            utilization=1.0,
        )
    )
    assert at_max.direction == ScalingDirection.NO_CHANGE
    assert at_max.new_capacity == 10
    assert "Max Capacity" in at_max.trigger

    # Low utilization with empty queue -> scale down (4 -> 2)
    down = scaler.evaluate(
        ScalingObservation(
            tick=5,
            sim_time_s=6,
            incoming_rps=1,
            active_concurrency=0.2,
            current_capacity=4,
            queue_length=0,
            avg_execution_ms=200,
            utilization=0.05,
        )
    )
    assert down.direction == ScalingDirection.SCALE_DOWN
    assert down.new_capacity == 2

    # Already at min capacity -> stay at min
    at_min = scaler.evaluate(
        ScalingObservation(
            tick=10,
            sim_time_s=11,
            incoming_rps=0,
            active_concurrency=0.0,
            current_capacity=2,
            queue_length=0,
            avg_execution_ms=200,
            utilization=0.0,
        )
    )
    assert at_min.direction == ScalingDirection.NO_CHANGE
    assert at_min.new_capacity == 2
    assert "Min Capacity" in at_min.trigger


def test_predictive_ema_calculation_and_stabilized_scale_down() -> None:
    cfg = ScalingConfig(
        strategy=ScalingStrategy.PREDICTIVE,
        min_capacity=2,
        max_capacity=50,
        target_utilization=0.70,
        ema_alpha=0.5,
        forecast_window=4,
        trend_weight=0.5,
        scale_up_cooldown_s=0,
        scale_down_cooldown_s=0,
        scale_down_stabilization_ticks=3,
    )
    scaler = PredictiveScaler(cfg)

    # Ramp workload: 20 -> 40 -> 80 RPS
    d0 = scaler.evaluate(
        ScalingObservation(0, 1, 20.0, 2.0, 5, 0, 200.0, 0.40)
    )
    # 20 * 0.2 / 0.7 = 5.71 -> ceil = 6
    assert d0.required_capacity == math.ceil((20.0 * 0.2) / 0.70)
    assert d0.direction == ScalingDirection.SCALE_UP

    d1 = scaler.evaluate(
        ScalingObservation(1, 2, 60.0, 5.0, d0.new_capacity, 0, 200.0, 0.80)
    )
    assert d1.predicted_rps > 40.0
    assert d1.direction == ScalingDirection.SCALE_UP
    assert d1.new_capacity > d0.new_capacity

    # Now drop to zero traffic -> must wait stabilization window (3 ticks) before scaling down
    cap = d1.new_capacity
    s1 = scaler.evaluate(ScalingObservation(2, 3, 0.0, 0.0, cap, 0, 200.0, 0.0))
    assert s1.direction == ScalingDirection.NO_CHANGE
    s2 = scaler.evaluate(ScalingObservation(3, 4, 0.0, 0.0, cap, 0, 200.0, 0.0))
    assert s2.direction == ScalingDirection.NO_CHANGE
    # Drain EMA further so required_capacity < cap
    s3 = scaler.evaluate(ScalingObservation(4, 5, 0.0, 0.0, cap, 0, 200.0, 0.0))
    if s3.required_capacity < cap:
        assert s3.direction == ScalingDirection.SCALE_DOWN
        assert s3.new_capacity < cap
        assert s3.new_capacity >= cfg.min_capacity


def test_deterministic_workload_and_zero_traffic_edge_case() -> None:
    cfg = SimulationConfig(
        scenario=WorkloadScenario.BURSTY,
        base_rps=15,
        peak_rps=90,
        duration_seconds=20,
        seed=12345,
        playback_delay_ms=0,
    )
    wg1 = WorkloadGenerator(cfg)
    wg2 = WorkloadGenerator(cfg)
    arr1 = [wg1.generate_substep_arrivals(t) for t in range(20)]
    arr2 = [wg2.generate_substep_arrivals(t) for t in range(20)]
    assert arr1 == arr2

    # Zero incoming traffic edge case
    zero_cfg = SimulationConfig(
        scenario=WorkloadScenario.CUSTOM,
        base_rps=0.0,
        peak_rps=0.0,
        duration_seconds=10,
        seed=1,
        playback_delay_ms=0,
    )
    sim = ServerlessSimulator(zero_cfg, ScalingConfig(min_capacity=2, initial_capacity=4))
    summary = sim.run_to_completion()
    assert summary.total_requests == 0
    assert summary.failed_requests == 0
    assert summary.queue_length == 0
    assert summary.available_capacity >= 2


def test_extreme_overload_queue_and_reset() -> None:
    sim_cfg = SimulationConfig(
        scenario=WorkloadScenario.EXTREME_OVERLOAD,
        base_rps=80,
        peak_rps=300,
        duration_seconds=15,
        avg_execution_ms=400,
        timeout_ms=600,
        max_queue_size=25,
        seed=7,
        playback_delay_ms=0,
    )
    scale_cfg = ScalingConfig(
        strategy=ScalingStrategy.REACTIVE,
        min_capacity=2,
        max_capacity=10,
        initial_capacity=2,
    )
    sim = ServerlessSimulator(sim_cfg, scale_cfg)
    summary = sim.run_to_completion()
    assert summary.status == SimulationStatus.COMPLETED
    assert summary.total_requests > 500
    assert summary.failed_requests > 0  # Overload with max_capacity=10 and max_queue=25 triggers failures

    sim.reset()
    reset_summary = sim.get_summary()
    assert reset_summary.status == SimulationStatus.IDLE
    assert reset_summary.elapsed_seconds == 0
    assert reset_summary.total_requests == 0
    assert reset_summary.history == []


def test_sudden_spike_comparison_predictive_vs_reactive() -> None:
    sim_cfg = SimulationConfig(
        scenario=WorkloadScenario.SUDDEN_SPIKE,
        base_rps=15,
        peak_rps=130,
        duration_seconds=45,
        avg_execution_ms=200,
        cold_start_ms=250,
        seed=42,
        playback_delay_ms=0,
    )
    result = run_strategy_comparison(ComparisonRequest(simulation_config=sim_cfg))
    assert result.reactive.total_requests == result.predictive.total_requests
    # Predictive controller should keep average queue wait & P95 latency lower than fixed-step reactive
    assert result.predictive.avg_queue_wait_ms <= result.reactive.avg_queue_wait_ms
    assert result.predictive.p95_latency_ms <= result.reactive.p95_latency_ms


def test_cost_estimation_calculations() -> None:
    estimator = CostEstimator()
    cost_with_pc = estimator.calculate(
        total_requests=1_000_000,
        total_execution_seconds=1000.0,
        provisioned_slot_seconds=2000.0,
        memory_mb=1024,
        provisioned_concurrency_enabled=True,
    )
    cost_without_pc = estimator.calculate(
        total_requests=1_000_000,
        total_execution_seconds=1000.0,
        provisioned_slot_seconds=2000.0,
        memory_mb=1024,
        provisioned_concurrency_enabled=False,
    )
    assert cost_with_pc.is_estimate is True
    assert cost_with_pc.request_cost == pytest.approx(0.20, rel=1e-4)
    assert cost_with_pc.provisioned_concurrency_cost > 0
    assert cost_without_pc.provisioned_concurrency_cost == 0.0
    assert cost_with_pc.total_estimated_cost > cost_without_pc.total_estimated_cost


def test_api_endpoints_and_persistence(tmp_path: Path) -> None:
    db_file = tmp_path / "test_autoscaler.db"
    app = create_app(db_url=f"sqlite:///{db_file}")

    with TestClient(app) as client:
        # Health
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "healthy"
        assert h.json()["mode"] == "LOCAL_SIMULATION"

        # Invalid scaling config -> 422
        bad_cfg = {
            "strategy": "predictive",
            "min_capacity": 20,
            "max_capacity": 5,
        }
        r_bad = client.post("/api/scaling/config", json=bad_cfg)
        assert r_bad.status_code == 422

        # Switch strategy
        r_strat = client.post("/api/scaling/strategy", json={"strategy": "reactive"})
        assert r_strat.status_code == 200
        assert r_strat.json()["strategy"] == "reactive"

        r_strat2 = client.post("/api/scaling/strategy", json={"strategy": "predictive"})
        assert r_strat2.status_code == 200
        assert r_strat2.json()["strategy"] == "predictive"

        # Start short simulation
        start_resp = client.post(
            "/api/simulation/start",
            json={
                "scenario": "sudden_spike",
                "base_rps": 15,
                "peak_rps": 80,
                "duration_seconds": 6,
                "seed": 42,
                "playback_delay_ms": 15,
            },
        )
        assert start_resp.status_code == 200
        assert start_resp.json()["status"] == "running"

        # Pause & resume
        p_resp = client.post("/api/simulation/pause")
        assert p_resp.status_code == 200
        res_resp = client.post("/api/simulation/resume")
        assert res_resp.status_code == 200

        # Wait briefly for completion
        for _ in range(30):
            m = client.get("/api/metrics").json()
            if m["status"] == "completed":
                break
            time.sleep(0.05)

        metrics = client.get("/api/metrics").json()
        assert metrics["status"] == "completed"
        assert metrics["total_requests"] > 0

        # Events & scaling status
        status_resp = client.get("/api/scaling/status")
        assert status_resp.status_code == 200
        events_resp = client.get("/api/scaling/events")
        assert events_resp.status_code == 200

        # Comparison run & persistence
        comp_resp = client.post(
            "/api/comparison/run",
            json={
                "simulation_config": {
                    "scenario": "sudden_spike",
                    "base_rps": 15,
                    "peak_rps": 100,
                    "duration_seconds": 15,
                    "seed": 42,
                    "playback_delay_ms": 0,
                }
            },
        )
        assert comp_resp.status_code == 200
        comp_data = comp_resp.json()
        assert "reactive" in comp_data and "predictive" in comp_data

        list_comp = client.get("/api/comparison/results")
        assert list_comp.status_code == 200
        assert len(list_comp.json()) >= 1

        # Reset
        reset_resp = client.post("/api/simulation/reset")
        assert reset_resp.status_code == 200
        assert reset_resp.json()["status"] == "idle"
        assert reset_resp.json()["total_requests"] == 0
