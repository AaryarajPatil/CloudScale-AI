from __future__ import annotations

import math
from typing import List

import numpy as np

from app.core.models import SimulationConfig, WorkloadScenario


class WorkloadGenerator:
    """
    Deterministic workload generator producing per-second target RPS and
    sub-second request arrival batches for various serverless traffic scenarios.
    """

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        self.arrival_rng = np.random.default_rng(config.seed)
        exec_seed = None if config.seed is None else config.seed + 99991
        self.exec_rng = np.random.default_rng(exec_seed)

    def target_rps_at(self, sim_time_s: int) -> float:
        """Compute the scenario's baseline target RPS at a given simulated second."""
        d = max(1, self.config.duration_seconds)
        p = sim_time_s / d
        base = self.config.base_rps
        peak = self.config.peak_rps
        scenario = self.config.scenario

        if scenario == WorkloadScenario.LOW:
            return max(0.0, min(base, 8.0) * (0.85 + 0.3 * math.sin(2 * math.pi * p)))

        if scenario == WorkloadScenario.NORMAL:
            # Steady moderate traffic with gentle sinusoidal wave
            return max(0.0, base * (0.90 + 0.25 * math.sin(2 * math.pi * p * 2)))

        if scenario == WorkloadScenario.SUDDEN_SPIKE:
            # Calm baseline -> rapid surge around 28%-58% -> return to baseline
            if p < 0.22:
                return base
            if p < 0.30:
                # Rapid 4-5s ramp into spike
                frac = (p - 0.22) / 0.08
                return base + (peak - base) * frac
            if p < 0.58:
                return peak
            if p < 0.68:
                frac = (p - 0.58) / 0.10
                return peak - (peak - base) * frac
            return base

        if scenario == WorkloadScenario.GRADUAL_INCREASE:
            # Steady ramp from base_rps up to peak_rps and slight plateau
            if p < 0.75:
                return base + (peak - base) * (p / 0.75)
            return peak

        if scenario == WorkloadScenario.BURSTY:
            # Alternating high bursts and low troughs
            cycle = (sim_time_s % 12) / 12.0
            if 0.20 <= cycle <= 0.50:
                return peak
            if 0.10 <= cycle < 0.20:
                return base + (peak - base) * ((cycle - 0.10) / 0.10)
            if 0.50 < cycle <= 0.60:
                return peak - (peak - base) * ((cycle - 0.50) / 0.10)
            return base * 0.75

        if scenario == WorkloadScenario.EXTREME_OVERLOAD:
            # Quickly climbs past peak_rps * 1.5 to stress queue limits & capacity ceilings
            if p < 0.15:
                return base
            if p < 0.30:
                return base + (peak * 1.5 - base) * ((p - 0.15) / 0.15)
            if p < 0.75:
                return peak * 1.5
            return base + (peak * 1.5 - base) * max(0.0, 1.0 - (p - 0.75) / 0.25)

        # CUSTOM: smooth ramp between base_rps and peak_rps with gentle oscillation
        return max(0.0, base + (peak - base) * (0.5 - 0.5 * math.cos(2 * math.pi * p)))

    def generate_substep_arrivals(self, sim_time_s: int, substeps: int = 10) -> List[int]:
        """
        Generate request counts for each sub-step (e.g. 100ms slice) inside a 1s tick.
        Uses Poisson sampling with the configured seed for reproducible jitter.
        """
        target = max(0.0, self.target_rps_at(sim_time_s))
        if target == 0.0:
            return [0] * substeps

        # Add small realistic traffic noise (+/- 6%) using arrival_rng only
        noisy_rps = max(0.0, target * float(self.arrival_rng.normal(1.0, 0.06)))
        lam_per_substep = noisy_rps / substeps
        counts = self.arrival_rng.poisson(lam=lam_per_substep, size=substeps)
        return [int(c) for c in counts]

    def sample_execution_seconds(self) -> float:
        """Sample a realistic request execution duration around avg_execution_ms."""
        mean_s = max(0.02, self.config.avg_execution_ms / 1000.0)
        # Mild log-normal variance around mean execution time
        sigma = 0.22
        mu = math.log(mean_s) - 0.5 * sigma * sigma
        sampled = float(self.exec_rng.lognormal(mean=mu, sigma=sigma))
        return max(0.02, sampled)
