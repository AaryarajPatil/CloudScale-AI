from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import List, Optional

from app.core.models import (
    ComparisonResult,
    MetricsSummary,
    ScalingConfig,
    ScalingDirection,
    ScalingEvent,
    ScalingStrategy,
    SimulationConfig,
)


class SQLiteStore:
    """Lightweight SQLite persistence layer for simulation runs, events, configs, and comparisons."""

    SCHEMA_VERSION = 1

    def __init__(self, db_url: str = "sqlite:///./autoscaler.db") -> None:
        if db_url.startswith("sqlite:///"):
            raw_path = db_url.replace("sqlite:///", "", 1)
        else:
            raw_path = db_url

        if raw_path == ":memory:":
            self.db_path = ":memory:"
            self._shared_mem_conn: Optional[sqlite3.Connection] = sqlite3.connect(
                ":memory:", check_same_thread=False
            )
            self._shared_mem_conn.row_factory = sqlite3.Row
        else:
            path_obj = Path(raw_path)
            if not path_obj.is_absolute():
                backend_dir = Path(__file__).resolve().parents[2]
                path_obj = backend_dir / path_obj
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = str(path_obj)
            self._shared_mem_conn = None

        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        if self._shared_mem_conn is not None:
            return self._shared_mem_conn
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _close_if_needed(self, conn: sqlite3.Connection) -> None:
        if self._shared_mem_conn is None:
            conn.close()

    def init_db(self) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS simulation_configs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    sim_config_json TEXT NOT NULL,
                    scaling_config_json TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS simulation_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    strategy TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_seconds INTEGER NOT NULL,
                    total_requests INTEGER NOT NULL,
                    successful_requests INTEGER NOT NULL,
                    failed_requests INTEGER NOT NULL,
                    avg_latency_ms REAL NOT NULL,
                    p95_latency_ms REAL NOT NULL,
                    cold_starts INTEGER NOT NULL,
                    estimated_cost_usd REAL NOT NULL,
                    summary_json TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS scaling_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    sim_time_s INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    previous_capacity INTEGER NOT NULL,
                    new_capacity INTEGER NOT NULL,
                    direction TEXT NOT NULL,
                    trigger TEXT NOT NULL,
                    predicted_workload_rps REAL NOT NULL,
                    actual_workload_rps REAL NOT NULL,
                    utilization REAL NOT NULL,
                    queue_length INTEGER NOT NULL,
                    reason TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS comparison_results (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    seed INTEGER,
                    duration_seconds INTEGER NOT NULL,
                    result_json TEXT NOT NULL
                )
                """
            )
            cur.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)",
                (self.SCHEMA_VERSION,),
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def save_config_snapshot(
        self, sim_config: SimulationConfig, scaling_config: ScalingConfig
    ) -> None:
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO simulation_configs (sim_config_json, scaling_config_json) VALUES (?, ?)",
                (sim_config.model_dump_json(), scaling_config.model_dump_json()),
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def save_simulation_run(self, summary: MetricsSummary) -> None:
        if not summary.run_id:
            return
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO simulation_runs (
                    run_id, strategy, scenario, status, duration_seconds,
                    total_requests, successful_requests, failed_requests,
                    avg_latency_ms, p95_latency_ms, cold_starts,
                    estimated_cost_usd, summary_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary.run_id,
                    summary.strategy.value,
                    summary.scenario.value,
                    summary.status.value,
                    summary.duration_seconds,
                    summary.total_requests,
                    summary.successful_requests,
                    summary.failed_requests,
                    summary.avg_latency_ms,
                    summary.p95_latency_ms,
                    summary.cold_starts,
                    summary.cost.total_estimated_cost,
                    summary.model_dump_json(),
                ),
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def save_scaling_event(self, event: ScalingEvent) -> int:
        conn = self._connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO scaling_events (
                    run_id, tick, sim_time_s, timestamp, strategy,
                    previous_capacity, new_capacity, direction, trigger,
                    predicted_workload_rps, actual_workload_rps, utilization,
                    queue_length, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.run_id or "default",
                    event.tick,
                    event.sim_time_s,
                    event.timestamp,
                    event.strategy.value,
                    event.previous_capacity,
                    event.new_capacity,
                    event.direction.value,
                    event.trigger,
                    event.predicted_workload_rps,
                    event.actual_workload_rps,
                    event.utilization,
                    event.queue_length,
                    event.reason,
                ),
            )
            conn.commit()
            return int(cur.lastrowid or 0)
        finally:
            self._close_if_needed(conn)

    def get_scaling_events(
        self,
        direction: Optional[ScalingDirection] = None,
        run_id: Optional[str] = None,
        limit: int = 200,
    ) -> List[ScalingEvent]:
        conn = self._connect()
        try:
            query = "SELECT * FROM scaling_events WHERE 1=1"
            params: list[object] = []
            if direction is not None:
                query += " AND direction = ?"
                params.append(direction.value)
            if run_id is not None:
                query += " AND run_id = ?"
                params.append(run_id)
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(query, params).fetchall()
            return [
                ScalingEvent(
                    id=row["id"],
                    run_id=row["run_id"],
                    tick=row["tick"],
                    sim_time_s=row["sim_time_s"],
                    timestamp=row["timestamp"],
                    strategy=ScalingStrategy(row["strategy"]),
                    previous_capacity=row["previous_capacity"],
                    new_capacity=row["new_capacity"],
                    direction=ScalingDirection(row["direction"]),
                    trigger=row["trigger"],
                    predicted_workload_rps=row["predicted_workload_rps"],
                    actual_workload_rps=row["actual_workload_rps"],
                    utilization=row["utilization"],
                    queue_length=row["queue_length"],
                    reason=row["reason"],
                )
                for row in rows
            ]
        finally:
            self._close_if_needed(conn)

    def get_recent_runs(self, limit: int = 20) -> List[MetricsSummary]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT summary_json FROM simulation_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [MetricsSummary.model_validate_json(r["summary_json"]) for r in rows]
        finally:
            self._close_if_needed(conn)

    def save_comparison(self, result: ComparisonResult) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO comparison_results (
                    id, created_at, scenario, seed, duration_seconds, result_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    result.id,
                    result.created_at,
                    result.scenario.value,
                    result.seed,
                    result.duration_seconds,
                    result.model_dump_json(),
                ),
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def get_comparisons(self, limit: int = 20) -> List[ComparisonResult]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT result_json FROM comparison_results ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [ComparisonResult.model_validate_json(r["result_json"]) for r in rows]
        finally:
            self._close_if_needed(conn)
