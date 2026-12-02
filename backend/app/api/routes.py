from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel

from app.api.manager import SimulationManager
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
)

router = APIRouter(prefix="/api", tags=["Auto-Scaler API"])


class StrategyUpdateRequest(BaseModel):
    strategy: ScalingStrategy


def get_manager(request: Request) -> SimulationManager:
    return request.app.state.manager


@router.get("/health")
async def health_check(request: Request) -> dict:
    mgr = get_manager(request)
    aws_status = mgr.aws_adapter.get_status()
    return {
        "status": "healthy",
        "mode": aws_status.mode,
        "simulation_status": mgr.simulator.status.value,
        "aws_configured": aws_status.aws_configured,
    }


@router.get("/metrics", response_model=MetricsSummary)
async def get_metrics(request: Request) -> MetricsSummary:
    mgr = get_manager(request)
    return mgr.get_metrics()


@router.get("/scaling/status", response_model=ScalingStatusResponse)
async def get_scaling_status(request: Request) -> ScalingStatusResponse:
    mgr = get_manager(request)
    return mgr.get_scaling_status()


@router.get("/scaling/events", response_model=List[ScalingEvent])
async def get_scaling_events(
    request: Request,
    direction: Optional[ScalingDirection] = Query(default=None),
    current_run_only: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1000),
) -> List[ScalingEvent]:
    mgr = get_manager(request)
    return mgr.get_scaling_events(
        direction=direction,
        current_run_only=current_run_only,
        limit=limit,
    )


@router.post("/simulation/start", response_model=MetricsSummary, status_code=status.HTTP_200_OK)
async def start_simulation(
    request: Request,
    config: Optional[SimulationConfig] = None,
) -> MetricsSummary:
    mgr = get_manager(request)
    return await mgr.start(config)


@router.post("/simulation/pause", response_model=MetricsSummary)
async def pause_simulation(request: Request) -> MetricsSummary:
    mgr = get_manager(request)
    return await mgr.pause()


@router.post("/simulation/resume", response_model=MetricsSummary)
async def resume_simulation(request: Request) -> MetricsSummary:
    mgr = get_manager(request)
    return await mgr.resume()


@router.post("/simulation/stop", response_model=MetricsSummary)
async def stop_simulation(request: Request) -> MetricsSummary:
    mgr = get_manager(request)
    return await mgr.stop()


@router.post("/simulation/reset", response_model=MetricsSummary)
async def reset_simulation(
    request: Request,
    config: Optional[SimulationConfig] = None,
) -> MetricsSummary:
    mgr = get_manager(request)
    return await mgr.reset(config)


@router.get("/simulation/config", response_model=SimulationConfig)
async def get_simulation_config(request: Request) -> SimulationConfig:
    mgr = get_manager(request)
    return mgr.sim_config


@router.get("/simulation/runs", response_model=List[MetricsSummary])
async def get_recent_runs(
    request: Request,
    limit: int = Query(default=15, ge=1, le=100),
) -> List[MetricsSummary]:
    mgr = get_manager(request)
    return mgr.get_recent_runs(limit=limit)


@router.post("/scaling/strategy", response_model=ScalingStatusResponse)
async def set_scaling_strategy(
    request: Request,
    body: StrategyUpdateRequest,
) -> ScalingStatusResponse:
    mgr = get_manager(request)
    return await mgr.set_strategy(body.strategy)


@router.post("/scaling/config", response_model=ScalingStatusResponse)
async def update_scaling_config(
    request: Request,
    config: ScalingConfig,
) -> ScalingStatusResponse:
    mgr = get_manager(request)
    try:
        return await mgr.update_scaling_config(config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/comparison/run", response_model=ComparisonResult)
async def run_comparison(
    request: Request,
    body: ComparisonRequest,
) -> ComparisonResult:
    mgr = get_manager(request)
    return mgr.run_comparison(body)


@router.get("/comparison/results", response_model=List[ComparisonResult])
async def get_comparison_results(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
) -> List[ComparisonResult]:
    mgr = get_manager(request)
    return mgr.get_comparisons(limit=limit)


@router.get("/pricing")
async def get_pricing_assumptions(request: Request) -> dict:
    mgr = get_manager(request)
    return mgr.pricing.model_dump()


@router.get("/aws/status")
async def get_aws_status(request: Request) -> dict:
    mgr = get_manager(request)
    s = mgr.aws_adapter.get_status()
    return {
        "mode": s.mode,
        "aws_configured": s.aws_configured,
        "region": s.region,
        "function_name": s.function_name,
        "sqs_configured": s.sqs_configured,
        "scaling_configured": s.scaling_configured,
        "message": s.message,
    }


ws_router = APIRouter()


@ws_router.websocket("/ws/metrics")
async def metrics_websocket(websocket: WebSocket) -> None:
    mgr: SimulationManager = websocket.app.state.manager
    await mgr.register_ws(websocket)
    try:
        while True:
            # Keep socket alive; client may send ping messages
            await websocket.receive_text()
    except WebSocketDisconnect:
        mgr.unregister_ws(websocket)
    except Exception:
        mgr.unregister_ws(websocket)
