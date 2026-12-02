# System Architecture

## Overview

The **Intelligent Serverless Auto-Scaling System** is architected with strict separation between **local discrete-time simulation (`LOCAL_SIMULATION`, default)** and **optional cloud integration (`AWS_CLOUD`)**.

```mermaid
flowchart TD
    UI[React + TypeScript Dashboard] -->|REST & WebSocket| API[FastAPI Backend]
    API --> MGR[Simulation Manager]
    MGR --> WG[Workload Generator]
    WG --> SIM[Serverless Simulation Engine]
    SIM --> Q[Request Queue]
    SIM --> EXEC[Function Execution Simulator]
    SIM --> MC[Metrics Collector]
    SIM --> CTRL{Scaling Controller}
    CTRL -->|Baseline| REACT[Reactive Threshold Scaler]
    CTRL -->|Proposed| PRED[Predictive EMA + Trend Scaler]
    SIM --> COST[Cost Estimator]
    MGR --> DB[(SQLite Persistence)]
    MGR -.->|Optional AWS_CLOUD Mode| AWS[AWS Adapter]
    AWS -.-> CW[Amazon CloudWatch]
    AWS -.-> SQS[Amazon SQS]
    AWS -.-> AAS[AWS Application Auto Scaling]
```

## Component Responsibilities

1. **Frontend Dashboard (`frontend/`)**:
   - Real-time monitoring console built with React, TypeScript, Tailwind CSS, and Recharts.
   - Subscribes to `/ws/metrics` for live 1-second telemetry snapshots and sends control commands via REST.
2. **FastAPI Backend (`backend/app/api/`)**:
   - Exposes REST endpoints for simulation lifecycle, scaling configuration, event history, and strategy comparison, plus WebSocket streaming.
3. **Workload Generator (`backend/app/simulator/workload.py`)**:
   - Produces deterministic (seeded) arrival streams across 7 traffic profiles: Normal, Sudden Spike, Gradual Increase, Bursty, Low, Extreme Overload, and Custom.
4. **Serverless Simulation Engine (`backend/app/simulator/engine.py`)**:
   - Runs 100ms sub-step request processing inside 1-second metric ticks.
   - Models FIFO request buffering, concurrent execution slots, cold-start initialization delays, request timeouts, and queue overflow drops.
5. **Intelligent Scaling Controller (`backend/app/scaling/`)**:
   - Compares a traditional fixed-threshold `ReactiveScaler` against an EMA + linear trend `PredictiveScaler` using Little's Law concurrency sizing.
6. **Cost Estimator (`backend/app/cost/estimator.py`)**:
   - Computes local cost estimates from `pricing_config.json` (request count, GB-seconds, and provisioned concurrency GB-seconds).
7. **SQLite Persistence (`backend/app/database/sqlite_store.py`)**:
   - Persists configuration snapshots, completed simulation runs, scaling events, and comparison results across backend restarts.

## Equivalent AWS Cloud Architecture

In production on AWS, the local components map to managed services:

- **API Gateway** receives incoming HTTP requests.
- **Amazon SQS** buffers asynchronous bursts and protects downstream concurrency.
- **AWS Lambda** executes requests in isolated microVMs (with native on-demand concurrency scaling).
- **Amazon CloudWatch** collects invocations, duration, errors, and queue depth metrics.
- **AWS Application Auto Scaling** adjusts **Provisioned Concurrency** on the Lambda alias (`live`) to reduce cold starts.

> **Important Distinction**: AWS Lambda already provides native automatic concurrency scaling for on-demand invocations. This project adds **proactive capacity planning and Provisioned Concurrency management** so warm execution capacity is prepared ahead of workload surges.
