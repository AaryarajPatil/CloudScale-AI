# Intelligent Serverless Auto-Scaling System for Cloud Applications

A complete full-stack cloud monitoring, workload simulation, and intelligent auto-scaling platform built with **React, TypeScript, Tailwind CSS, Recharts, FastAPI, NumPy, SQLite**, and an optional **AWS SAM** deployment stack.

> **Default Execution Mode**: Runs 100% locally in `LOCAL_SIMULATION` mode with **zero AWS account or credentials required**.

---

## Table of Contents
1. [Problem Statement & Objectives](#problem-statement--objectives)
2. [Existing vs. Proposed System](#existing-vs-proposed-system)
3. [System Architecture](#system-architecture)
4. [Technology Stack](#technology-stack)
5. [Intelligent Scaling Algorithm](#intelligent-scaling-algorithm)
6. [Simulation Methodology & Cost Estimation](#simulation-methodology--cost-estimation)
7. [Installation & Running Locally](#installation--running-locally)
8. [Running Simulations & Strategy Comparisons](#running-simulations--strategy-comparisons)
9. [API Documentation](#api-documentation)
10. [Optional AWS Deployment](#optional-aws-deployment)
11. [Testing](#testing)
12. [Limitations & Future Scope](#limitations--future-scope)

---

## Problem Statement & Objectives

Serverless platforms scale dynamically, yet sudden workload bursts often trigger **cold starts**, **queue buildup**, **increased P95 latency**, and **request timeouts** when scaling reacts only after resource saturation. Conversely, static over-provisioning inflates cloud bills.

**Project Objectives:**
- Handle sudden traffic spikes while minimizing queuing delay and tail latency.
- Scale down gradually during low traffic to control estimated execution costs.
- Forecast upcoming demand using statistical time-series smoothing (EMA + trend) instead of relying solely on fixed utilization thresholds.
- Benchmark **Intelligent Predictive Scaling** against **Traditional Reactive Scaling** under identical deterministic workloads.
- Persist simulation runs, scaling events, and comparison benchmarks in SQLite.

---

## Existing vs. Proposed System

| Aspect | Existing (Reactive Threshold Scaling) | Proposed (Intelligent Predictive Scaling) |
| :--- | :--- | :--- |
| **Trigger** | Fixed CPU/concurrency thresholds (`>70%` / `<30%`) | EMA + linear trend forecast + queue-aware sizing |
| **Scale-Up** | Fixed incremental steps across cooldowns | Proactive single-step jump to Little's Law target |
| **Scale-Down** | Fixed step after cooldown | Stabilization window + gradual 50% step-down |
| **Cold Starts** | Reactive slots suffer cold starts during spikes | Pre-warmed provisioned concurrency reduces cold starts |
| **Explainability** | Threshold breach alerts | Full natural-language reasoning + live formula telemetry |

---

## System Architecture

```mermaid
flowchart TD
    UI[React + TypeScript Dashboard] -->|REST + WebSocket /ws/metrics| API[FastAPI Backend]
    API --> MGR[Simulation Manager]
    MGR --> WG[Workload Generator]
    WG --> SIM[Serverless Simulation Engine]
    SIM --> Q[FIFO Request Queue]
    SIM --> EXEC[Concurrent Slot Executor]
    SIM --> COST[Cost Estimator]
    SIM --> CTRL{Scaling Controller}
    CTRL --> REACT[Reactive Scaler]
    CTRL --> PRED[Predictive EMA Scaler]
    MGR --> DB[(SQLite Database)]
    MGR -.->|Optional AWS_CLOUD| AWS[AWS Adapter: CloudWatch / SQS / App Auto Scaling]
```

See [docs/architecture.md](docs/architecture.md) for full architectural details.

---

## Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React
- **Backend**: Python, FastAPI, Pydantic v2, Uvicorn, WebSockets
- **Simulation & Forecasting**: NumPy, Pandas
- **Database**: SQLite (with schema versioning)
- **Optional Cloud**: AWS SAM (`template.yaml`), API Gateway, AWS Lambda, Amazon SQS, Amazon CloudWatch, AWS Application Auto Scaling, Boto3

---

## Intelligent Scaling Algorithm

1. Collect recent incoming request-rate (`incoming_rps`) measurements.
2. Compute **Exponential Moving Average (EMA)** with configurable `ema_alpha`.
3. Estimate short-term linear slope over `forecast_window` ticks and project `predicted_rps`.
4. Compute Little's Law concurrency demand including queue backlog:
   - `Required Concurrency = (Predicted RPS × Avg Execution Duration_s) + (Queue Length × Avg Execution Duration_s)`
   - `Required Capacity = ceil(Required Concurrency / Target Utilization)`
5. Clamp to `[min_capacity, max_capacity]`, scale up proactively, and scale down gradually after `scale_down_stabilization_ticks` consecutive low-demand ticks.

See [docs/scaling_algorithm.md](docs/scaling_algorithm.md) for equations and limitations.

---

## Simulation Methodology & Cost Estimation

- **Sub-step Discrete Simulation**: Each 1-second tick simulates 10 sub-steps (`100ms` each) using a seeded `numpy.random.default_rng` for reproducible Poisson arrivals and log-normal execution durations.
- **Scenarios**: `normal`, `sudden_spike`, `gradual_increase`, `bursty`, `low`, `extreme_overload`, and `custom`.
- **Cost Estimator**: Reads configurable rates from [`backend/pricing_config.json`](backend/pricing_config.json) (`request_cost_per_million`, `gb_second_cost`, `provisioned_concurrency_gb_second_cost`). Edit this JSON file to adjust pricing assumptions. All local simulation costs are clearly labeled as estimates.

---

## Installation & Running Locally

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm

### 1. Start the Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Backend API: `http://127.0.0.1:8000`
- Swagger UI Docs: `http://127.0.0.1:8000/docs`

### 2. Start the Frontend
In a second terminal:
```bash
cd frontend
npm install
npm run dev
```
- Frontend Dashboard: `http://localhost:5173`

*(Optional Docker Compose: `docker compose up --build` from the project root.)*

---

## Running Simulations & Strategy Comparisons

1. Open **Workload Simulator**, choose a scenario (e.g., *Sudden Traffic Spike*), adjust RPS/duration/seed if desired, and click **Start Simulation**.
2. Watch **Overview Dashboard** update in real time via WebSockets.
3. Open **Auto-Scaling Controller** to switch between `Reactive` and `Predictive` scaling or tune EMA/cooldown parameters.
4. Open **Scaling Event History** to filter scale-up and scale-down explanations.
5. Open **Performance Comparison** and click **Run Comparison** to benchmark Reactive vs. Predictive on the exact same workload and random seed.

---

## API Documentation

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check and active execution mode |
| `GET` | `/api/metrics` | Current simulation summary and metric history |
| `GET` | `/api/scaling/status` | Active controller status and reasoning |
| `GET` | `/api/scaling/events` | Scaling event history (filterable by direction) |
| `POST` | `/api/simulation/start` | Start simulation with `SimulationConfig` |
| `POST` | `/api/simulation/pause` | Pause running simulation |
| `POST` | `/api/simulation/resume` | Resume paused simulation |
| `POST` | `/api/simulation/stop` | Stop and persist simulation run |
| `POST` | `/api/simulation/reset` | Reset simulation state |
| `POST` | `/api/scaling/strategy` | Switch between `reactive` and `predictive` |
| `POST` | `/api/scaling/config` | Update scaling controller parameters |
| `POST` | `/api/comparison/run` | Run deterministic Reactive vs. Predictive benchmark |
| `GET` | `/api/comparison/results` | Fetch saved comparison results from SQLite |
| `GET` | `/api/pricing` | View configurable cost assumptions |
| `GET` | `/api/aws/status` | Check optional AWS configuration status |
| `WS` | `/ws/metrics` | Real-time telemetry WebSocket stream |

---

## Optional AWS Deployment

See [docs/aws_deployment.md](docs/aws_deployment.md) and [`infrastructure/template.yaml`](infrastructure/template.yaml). Never store AWS credentials in frontend code or commit `.env` files.

---

## Testing

```bash
cd backend
.venv\Scripts\python -m pytest -v
```

---

## Limitations & Future Scope

- Local simulation models concurrency slots and FIFO queuing deterministically rather than OS container cold-boot kernel behavior.
- EMA + linear trend is a statistical forecasting heuristic and cannot foresee zero-notice external flash spikes before the first ramp tick.
- Future enhancements include seasonal ARIMA/ML forecasting, multi-function DAG dependencies, and automated load-generator integration against live AWS endpoints.
