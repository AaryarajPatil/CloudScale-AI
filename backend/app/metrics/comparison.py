from __future__ import annotations

import uuid
from typing import Dict, Optional

import numpy as np

from app.core.models import (
    ComparisonMetrics,
    ComparisonRequest,
    ComparisonResult,
    ScalingConfig,
    ScalingStrategy,
)
from app.simulator.engine import ServerlessSimulator


def _pct_improvement(baseline: float, proposed: float, lower_is_better: bool = True) -> Optional[float]:
    """
    Calculate percentage improvement only when the baseline is meaningfully non-zero.
    Returns None if baseline == 0 so callers never fabricate divisions by zero.
    """
    if baseline <= 0.0:
        return None
    if lower_is_better:
        return round(((baseline - proposed) / baseline) * 100.0, 2)
    return round(((proposed - baseline) / baseline) * 100.0, 2)


def _run_single(sim_config, scaling_config: ScalingConfig) -> ComparisonMetrics:
    sim_cfg_fast = sim_config.model_copy(update={"playback_delay_ms": 0})
    simulator = ServerlessSimulator(sim_cfg_fast, scaling_config)
    summary = simulator.run_to_completion()

    max_queue = max((p.queue_length for p in summary.history), default=0)
    avg_util = float(np.mean([p.utilization for p in summary.history])) if summary.history else 0.0

    return ComparisonMetrics(
        strategy=scaling_config.strategy,
        total_requests=summary.total_requests,
        successful_requests=summary.successful_requests,
        failed_requests=summary.failed_requests,
        avg_latency_ms=summary.avg_latency_ms,
        p95_latency_ms=summary.p95_latency_ms,
        avg_queue_wait_ms=summary.avg_queue_wait_ms,
        max_queue_length=max_queue,
        total_scaling_events=summary.total_scaling_events,
        cold_starts=summary.cold_starts,
        avg_utilization=round(avg_util, 4),
        estimated_cost_usd=summary.cost.total_estimated_cost,
        timeline=summary.history,
        events=simulator.events,
    )


def run_strategy_comparison(
    request: ComparisonRequest,
    base_scaling_config: Optional[ScalingConfig] = None,
) -> ComparisonResult:
    """
    Execute Reactive and Predictive scaling controllers under the exact same
    SimulationConfig and random seed for an apples-to-apples comparison.
    """
    sim_cfg = request.simulation_config
    if sim_cfg.seed is None:
        sim_cfg = sim_cfg.model_copy(update={"seed": 42})

    template = base_scaling_config or ScalingConfig()

    reactive_cfg = (request.reactive_config or template).model_copy(
        update={"strategy": ScalingStrategy.REACTIVE}
    )
    predictive_cfg = (request.predictive_config or template).model_copy(
        update={"strategy": ScalingStrategy.PREDICTIVE}
    )

    reactive_metrics = _run_single(sim_cfg, reactive_cfg)
    predictive_metrics = _run_single(sim_cfg, predictive_cfg)

    improvements: Dict[str, Optional[float]] = {
        "avg_latency_pct": _pct_improvement(
            reactive_metrics.avg_latency_ms, predictive_metrics.avg_latency_ms, lower_is_better=True
        ),
        "p95_latency_pct": _pct_improvement(
            reactive_metrics.p95_latency_ms, predictive_metrics.p95_latency_ms, lower_is_better=True
        ),
        "failed_requests_pct": _pct_improvement(
            float(reactive_metrics.failed_requests),
            float(predictive_metrics.failed_requests),
            lower_is_better=True,
        ),
        "queue_wait_pct": _pct_improvement(
            reactive_metrics.avg_queue_wait_ms,
            predictive_metrics.avg_queue_wait_ms,
            lower_is_better=True,
        ),
        "cold_starts_pct": _pct_improvement(
            float(reactive_metrics.cold_starts),
            float(predictive_metrics.cold_starts),
            lower_is_better=True,
        ),
        "cost_diff_pct": _pct_improvement(
            reactive_metrics.estimated_cost_usd,
            predictive_metrics.estimated_cost_usd,
            lower_is_better=True,
        ),
    }

    summary_parts = [
        f"Compared Reactive vs Intelligent Predictive scaling on '{sim_cfg.scenario.value}' "
        f"({sim_cfg.duration_seconds}s, seed={sim_cfg.seed})."
    ]
    if improvements["p95_latency_pct"] is not None:
        p95_imp = improvements["p95_latency_pct"]
        verb = "improved" if p95_imp >= 0 else "changed"
        summary_parts.append(
            f"P95 latency {verb} by {abs(p95_imp):.1f}% "
            f"({reactive_metrics.p95_latency_ms:.1f}ms -> {predictive_metrics.p95_latency_ms:.1f}ms)."
        )
    if improvements["queue_wait_pct"] is not None:
        q_imp = improvements["queue_wait_pct"]
        verb = "improved" if q_imp >= 0 else "changed"
        summary_parts.append(
            f"Average queue wait {verb} by {abs(q_imp):.1f}% "
            f"({reactive_metrics.avg_queue_wait_ms:.1f}ms -> {predictive_metrics.avg_queue_wait_ms:.1f}ms)."
        )
    summary_parts.append(
        f"Failed requests: {reactive_metrics.failed_requests} (Reactive) vs "
        f"{predictive_metrics.failed_requests} (Predictive)."
    )

    return ComparisonResult(
        id=str(uuid.uuid4())[:8],
        scenario=sim_cfg.scenario,
        seed=sim_cfg.seed,
        duration_seconds=sim_cfg.duration_seconds,
        reactive=reactive_metrics,
        predictive=predictive_metrics,
        improvements=improvements,
        summary=" ".join(summary_parts),
    )
