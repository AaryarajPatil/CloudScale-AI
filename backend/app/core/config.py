from __future__ import annotations

import json
import os
from enum import Enum
from pathlib import Path
from typing import List

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppMode(str, Enum):
    LOCAL_SIMULATION = "LOCAL_SIMULATION"
    AWS_CLOUD = "AWS_CLOUD"


class PricingConfig(BaseModel):
    currency: str = "USD"
    note: str = (
        "Configurable local cost estimation parameters. "
        "All costs computed in LOCAL_SIMULATION mode are estimates."
    )
    request_cost_per_million: float = 0.20
    gb_second_cost: float = 0.0000166667
    provisioned_concurrency_gb_second_cost: float = 0.0000041667
    default_memory_mb: int = 512
    cold_start_overhead_ms: float = 150.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_MODE: AppMode = AppMode.LOCAL_SIMULATION
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    DATABASE_URL: str = "sqlite:///./autoscaler.db"
    PRICING_CONFIG_PATH: str = "pricing_config.json"

    # Optional AWS settings (only used when APP_MODE == AWS_CLOUD)
    AWS_REGION: str = "us-east-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_LAMBDA_FUNCTION_NAME: str = "intelligent-autoscaler-worker"
    AWS_SQS_QUEUE_URL: str = ""
    AWS_SCALING_RESOURCE_ID: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


def load_pricing_config(path: str | Path | None = None) -> PricingConfig:
    backend_dir = Path(__file__).resolve().parents[2]
    target = Path(path) if path else backend_dir / "pricing_config.json"
    if not target.is_absolute():
        target = backend_dir / target
    if target.exists():
        with target.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return PricingConfig(**data)
    return PricingConfig()


settings = Settings()
pricing_config = load_pricing_config(os.getenv("PRICING_CONFIG_PATH", settings.PRICING_CONFIG_PATH))
