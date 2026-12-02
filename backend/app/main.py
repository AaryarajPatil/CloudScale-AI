from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.manager import SimulationManager
from app.api.routes import router, ws_router
from app.core.config import settings


def create_app(db_url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.manager = SimulationManager(db_url=db_url)
        yield
        await app.state.manager.stop()

    app = FastAPI(
        title="Intelligent Serverless Auto-Scaling System",
        description=(
            "REST and WebSocket API for simulating serverless workloads, comparing "
            "traditional reactive scaling against EMA-based predictive auto-scaling, "
            "estimating cloud costs, and optionally integrating with AWS."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list + ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)
    app.include_router(ws_router)
    return app


app = create_app()
