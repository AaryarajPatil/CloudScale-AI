from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket

from app.aws.adapter import AWSAdapter
from app.core.config import PricingConfig, pricing_config, settings
from app.core.models import (
    ComparisonRequest,
    ComparisonResult,
    MetricsSummary,
    ScalingConfig,
    ScalingDirection,
    ScalingEvent,
    ScalingStatusResponse,
    ScalingStrategy,
    SimulationConfig,
    SimulationStatus,
)
from app.cost.estimator import CostEstimator
from app.database.sqlite_store import SQLiteStore
from app.metrics.comparison import run_strategy_comparison
from app.simulator.engine import ServerlessSimulator


class SimulationManager:
    """Coordinates the active simulation loop, SQLite persistence, and WebSocket broadcasts."""

    def __init__(self, db_url: Optional[str] = None) -> None:
        self.store = SQLiteStore(db_url or settings.DATABASE_URL)
        self.aws_adapter = AWSAdapter()
        self.pricing: PricingConfig = pricing_config
        self.cost_estimator = CostEstimator(self.pricing)

        self.sim_config = SimulationConfig()
        self.scaling_config = ScalingConfig()
        self.simulator = ServerlessSimulator(
            self.sim_config, self.scaling_config, self.cost_estimator
        )

        self._task: Optional[asyncio.Task[None]] = None
        self._lock = asyncio.Lock()
        self._websockets: Set[WebSocket] = set()

    async def register_ws(self, ws: WebSocket) -> None:
        await ws.accept()
        self._websockets.add(ws)
        await self._send_snapshot_to(ws)

    def unregister_ws(self, ws: WebSocket) -> None:
        self._websockets.discard(ws)

    async def _send_snapshot_to(self, ws: WebSocket) -> None:
        payload = self._build_ws_payload()
        await ws.send_json(payload)

    def _build_ws_payload(self) -> Dict[str, Any]:
        return {
            "type": "metrics_update",
            "summary": self.get_metrics().model_dump(),
            "scaling_status": self.get_scaling_status().model_dump(),
            "recent_events": [e.model_dump() for e in self.simulator.events[-25:]],
        }

    async def broadcast(self) -> None:
        if not self._websockets:
            return
        payload = self._build_ws_payload()
        dead: List[WebSocket] = []
        for ws in list(self._websockets):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._websockets.discard(ws)

    async def _run_loop(self) -> None:
        try:
            while self.simulator.status == SimulationStatus.RUNNING:
                async with self._lock:
                    if self.simulator.status != SimulationStatus.RUNNING:
                        break
                    prev_event_count = len(self.simulator.events)
                    self.simulator.step()
                    new_events = self.simulator.events[prev_event_count:]
                    for ev in new_events:
                        ev.id = self.store.save_scaling_event(ev)

                    if self.simulator.status == SimulationStatus.COMPLETED:
                        self.store.save_simulation_run(self.simulator.get_summary())

                await self.broadcast()

                if self.simulator.status != SimulationStatus.RUNNING:
                    break
                delay_s = max(0.01, self.sim_config.playback_delay_ms / 1000.0)
                await asyncio.sleep(delay_s)
        except asyncio.CancelledError:
            pass

    async def start(self, config: Optional[SimulationConfig] = None) -> MetricsSummary:
        await self._cancel_task()
        async with self._lock:
            if config is not None:
                self.sim_config = config
            self.simulator.reset(self.sim_config, self.scaling_config)
            self.simulator.status = SimulationStatus.RUNNING
            self.store.save_config_snapshot(self.sim_config, self.scaling_config)
        await self.broadcast()
        self._task = asyncio.create_task(self._run_loop())
        return self.get_metrics()

    async def pause(self) -> MetricsSummary:
        async with self._lock:
            if self.simulator.status == SimulationStatus.RUNNING:
                self.simulator.status = SimulationStatus.PAUSED
        await self._cancel_task()
        await self.broadcast()
        return self.get_metrics()

    async def resume(self) -> MetricsSummary:
        should_spawn = False
        async with self._lock:
            if self.simulator.status == SimulationStatus.PAUSED:
                self.simulator.status = SimulationStatus.RUNNING
                should_spawn = True
        if should_spawn:
            self._task = asyncio.create_task(self._run_loop())
        await self.broadcast()
        return self.get_metrics()

    async def stop(self) -> MetricsSummary:
        await self._cancel_task()
        async with self._lock:
            if self.simulator.status in (SimulationStatus.RUNNING, SimulationStatus.PAUSED):
                self.simulator.status = SimulationStatus.STOPPED
                self.store.save_simulation_run(self.simulator.get_summary())
        await self.broadcast()
        return self.get_metrics()

    async def reset(self, config: Optional[SimulationConfig] = None) -> MetricsSummary:
        await self._cancel_task()
        async with self._lock:
            if config is not None:
                self.sim_config = config
            self.simulator.reset(self.sim_config, self.scaling_config)
            self.simulator.status = SimulationStatus.IDLE
        await self.broadcast()
        return self.get_metrics()

    async def _cancel_task(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None

    async def set_strategy(self, strategy: ScalingStrategy) -> ScalingStatusResponse:
        async with self._lock:
            self.scaling_config = self.scaling_config.model_copy(update={"strategy": strategy})
            self.simulator.update_scaling_config(self.scaling_config)
            self.store.save_config_snapshot(self.sim_config, self.scaling_config)
        await self.broadcast()
        return self.get_scaling_status()

    async def update_scaling_config(self, config: ScalingConfig) -> ScalingStatusResponse:
        async with self._lock:
            self.scaling_config = config
            self.simulator.update_scaling_config(config)
            self.store.save_config_snapshot(self.sim_config, self.scaling_config)
        await self.broadcast()
        return self.get_scaling_status()

    def get_metrics(self) -> MetricsSummary:
        summary = self.simulator.get_summary()
        summary.mode = settings.APP_MODE.value
        return summary

    def get_scaling_status(self) -> ScalingStatusResponse:
        dec = self.simulator.last_decision
        return ScalingStatusResponse(
            strategy=self.scaling_config.strategy,
            current_capacity=self.simulator.available_capacity,
            predicted_workload_rps=dec.predicted_rps,
            required_capacity=dec.required_capacity,
            utilization=dec.utilization,
            cooldown_remaining_s=dec.cooldown_remaining_s,
            last_decision_reason=dec.reason,
            config=self.scaling_config,
        )

    def get_scaling_events(
        self,
        direction: Optional[ScalingDirection] = None,
        current_run_only: bool = False,
        limit: int = 200,
    ) -> List[ScalingEvent]:
        if current_run_only:
            events = self.simulator.events
            if direction is not None:
                events = [e for e in events if e.direction == direction]
            return list(reversed(events[-limit:]))
        return self.store.get_scaling_events(direction=direction, limit=limit)

    def run_comparison(self, req: ComparisonRequest) -> ComparisonResult:
        result = run_strategy_comparison(req, self.scaling_config)
        self.store.save_comparison(result)
        return result

    def get_comparisons(self, limit: int = 20) -> List[ComparisonResult]:
        return self.store.get_comparisons(limit=limit)

    def get_recent_runs(self, limit: int = 20) -> List[MetricsSummary]:
        return self.store.get_recent_runs(limit=limit)
