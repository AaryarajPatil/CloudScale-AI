from __future__ import annotations

from app.core.config import PricingConfig, pricing_config
from app.core.models import CostBreakdown


class CostEstimator:
    """Estimates local serverless execution costs from configurable assumptions."""

    def __init__(self, config: PricingConfig | None = None) -> None:
        self.config = config or pricing_config

    def calculate(
        self,
        total_requests: int,
        total_execution_seconds: float,
        provisioned_slot_seconds: float,
        memory_mb: int,
        provisioned_concurrency_enabled: bool = True,
    ) -> CostBreakdown:
        memory_gb = memory_mb / 1024.0
        total_gb_seconds = total_execution_seconds * memory_gb

        request_cost = (total_requests / 1_000_000.0) * self.config.request_cost_per_million
        compute_cost = total_gb_seconds * self.config.gb_second_cost

        provisioned_cost = 0.0
        if provisioned_concurrency_enabled and provisioned_slot_seconds > 0:
            provisioned_gb_seconds = provisioned_slot_seconds * memory_gb
            provisioned_cost = (
                provisioned_gb_seconds * self.config.provisioned_concurrency_gb_second_cost
            )

        total_cost = request_cost + compute_cost + provisioned_cost

        return CostBreakdown(
            is_estimate=True,
            currency=self.config.currency,
            request_cost=round(request_cost, 6),
            compute_cost=round(compute_cost, 6),
            provisioned_concurrency_cost=round(provisioned_cost, 6),
            total_estimated_cost=round(total_cost, 6),
            total_gb_seconds=round(total_gb_seconds, 4),
            memory_mb=memory_mb,
        )
