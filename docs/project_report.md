# Academic Project Report

## Title
**Design and Development of an Intelligent Serverless Auto-Scaling System for Cloud Applications**

---

## 1. Abstract

Serverless computing (Function as a Service, or FaaS) relieves developers of server provisioning by allocating execution containers dynamically on demand. However, sudden workload spikes can still cause **cold-start latency**, **request queuing delays**, and **timeout failures** when capacity reacts too slowly, while over-provisioning wastes cloud budget. This project designs and implements an **Intelligent Serverless Auto-Scaling System** featuring a discrete-time serverless simulation engine, an Exponential Moving Average (EMA) + linear trend predictive scaling controller, a traditional reactive threshold baseline, a configurable cost estimator, SQLite persistence, a real-time React/FastAPI monitoring dashboard, and an optional AWS SAM deployment stack.

---

## 2. Cloud Computing Concepts Implemented

1. **Serverless Computing**: A cloud execution model where the provider dynamically manages infrastructure allocation, patching, and scaling, charging users primarily for actual compute usage rather than idle virtual machines.
2. **Function as a Service (FaaS)**: Event-driven execution of stateless functions (modeled locally by our concurrent execution slots and in AWS via `AWS::Serverless::Function`).
3. **Elasticity**: The ability of a system to acquire execution capacity rapidly during traffic surges and release capacity when demand subsides.
4. **Auto-Scaling**: Automated adjustment of compute capacity based on telemetry. We compare **Reactive Threshold Scaling** (scale on `>70%` / `<30%` utilization) against **Predictive Scaling** (EMA + trend forecasting + Little's Law sizing).
5. **Concurrency**: The number of simultaneous in-flight function executions handled at a given instant (`active_concurrency` vs `available_capacity`).
6. **Provisioned Concurrency**: Pre-initialized execution environments kept warm ahead of incoming requests to eliminate cold-start delays. While AWS Lambda provides native on-demand concurrency scaling, our controller models intelligent Provisioned Concurrency management.
7. **Load Balancing**: Distributing incoming requests evenly across available warm execution slots and buffering excess bursts when all slots are busy.
8. **Message Queues**: Decoupling request arrival from execution using a FIFO queue (`collections.deque` locally, `Amazon SQS` with Dead-Letter Queue in AWS) to absorb transient bursts and prevent immediate overload drops.
9. **Monitoring & Observability**: Continuous collection and WebSocket streaming of throughput (RPS), latency (Avg & P95), queue depth, cold starts, utilization, and explainable scaling event logs (`Amazon CloudWatch` in AWS).
10. **Cost Optimization**: Balancing performance SLAs against execution and provisioned concurrency costs using configurable pricing assumptions (`pricing_config.json`) and gradual scale-down stabilization.

---

## 3. System Architecture

```mermaid
flowchart LR
    Client[Incoming Workload] --> API[FastAPI / API Gateway]
    API --> Queue[FIFO Request Queue / SQS]
    Queue --> Pool[Concurrent Function Slots / AWS Lambda]
    Pool --> Metrics[Metrics Collector / CloudWatch]
    Metrics --> Controller[Intelligent Predictive Controller]
    Controller -->|Proactive Capacity Target| Pool
    Metrics --> Cost[Cost Estimator]
    Metrics --> DB[(SQLite History)]
    Metrics --> Dashboard[React Monitoring Console]
```

---

## 4. Methodology & Algorithm Design

### 4.1 Discrete-Time Serverless Simulator
Each 1-second simulation tick executes 10 sub-steps (`100 ms` resolution). Using a seeded random generator (`numpy.random.default_rng`), incoming Poisson arrivals are placed into a bounded FIFO queue. Free execution slots dequeue requests; un-warmed slots incur a configurable `cold_start_ms` initialization penalty before executing the request's sampled duration. Requests waiting beyond `timeout_ms` or arriving at a full queue are recorded as failures.

### 4.2 Baseline vs. Intelligent Scaling
- **Reactive Baseline**: Checks utilization at each tick; scales up by a fixed step (`+3` slots) above `70%` utilization and down (`-2` slots) below `30%`, constrained by cooldown timers.
- **Intelligent Predictive Controller**:
  1. Smooths incoming RPS using an **Exponential Moving Average (EMA)**.
  2. Estimates short-term rate of change (linear slope over `forecast_window`).
  3. Computes predicted RPS and adds queue-drain demand.
  4. Applies **Little's Law**: $\text{Required Capacity} = \lceil ((\hat{R} + Q) \cdot \bar{d}_{\text{exec}}) / U_{\text{target}} \rceil$.
  5. Scales up proactively in one jump and scales down gradually after a stabilization window to prevent oscillation.

---

## 5. Experimental Evaluation (Head-to-Head Comparison)

Using the built-in **Performance Comparison** module with identical workload scenarios and random seeds (e.g., `sudden_spike`, `duration=60s`, `seed=42`), the system measures:
- Average & P95 response latency
- Queue waiting time and peak queue depth
- Failed requests (timeouts and overflows)
- Cold-start count
- Total scaling events and average capacity utilization
- Estimated execution + provisioned concurrency cost

All percentage improvements are computed directly from the simulated baseline and proposed runs without synthetic overrides.

---

## 6. Conclusion & Future Scope

The project demonstrates that combining lightweight time-series forecasting (EMA + trend) with queue-aware Little's Law capacity sizing significantly reduces queuing delays, tail latency, and cold-start penalties compared to fixed-threshold reactive scaling while preserving full explainability.

**Future Scope**:
- Seasonal Holt-Winters or ARIMA forecasting for multi-day periodic traffic.
- Multi-function DAG workflow orchestration and memory-tier auto-tuning.
- Live load-testing integration against deployed AWS SAM endpoints.
