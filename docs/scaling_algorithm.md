# Intelligent Auto-Scaling Algorithm

## 1. Traditional Reactive Scaling (Baseline)

The baseline `ReactiveScaler` represents standard threshold-driven auto-scaling:

- **Scale Up**: When observed concurrency utilization exceeds `reactive_upper_threshold` (default `70%`), or when requests back up in the queue while slots are saturated (`utilization >= 85%` with `queue_length > 0`), capacity increases by a fixed step (`reactive_scale_up_step`, default `+3` slots), respecting `scale_up_cooldown_s` and `max_capacity`.
- **Scale Down**: When utilization falls below `reactive_lower_threshold` (default `30%`) and the queue is empty, capacity decreases by `reactive_scale_down_step` (default `-2` slots), respecting `scale_down_cooldown_s` and `min_capacity`.

**Limitation**: Because it reacts only *after* utilization crosses a threshold and steps up incrementally across cooldown intervals, sudden spikes cause temporary queue buildup, higher tail latency, cold starts on newly added slots, and potential request timeouts.

---

## 2. Intelligent Predictive Scaling (EMA + Trend + Little's Law)

The proposed `PredictiveScaler` uses lightweight statistical time-series forecasting (not black-box deep learning) so every scaling decision is fast, deterministic, and explainable.

### Step 1: Exponential Moving Average (EMA)

Given incoming request rate $R_t$ (requests/second) at tick $t$ and smoothing factor $\alpha \in (0, 1)$ (default `0.45`):

$$\text{EMA}_t = \alpha R_t + (1 - \alpha)\,\text{EMA}_{t-1}$$

Higher $\alpha$ weights recent observations more heavily, allowing quick adaptation to traffic shifts while filtering single-tick noise.

### Step 2: Short-Term Linear Trend Projection

Over the recent `forecast_window` ticks (default `5`), the controller fits a least-squares linear slope $m$ (RPS change per second) and projects upcoming workload:

$$\hat{R}_{t+1} = \max\Big(0,\; \text{EMA}_t + w_{\text{trend}} \cdot m\Big)$$

When a sharp positive ramp is detected ($m > 2.0\text{ RPS/s}$), the forecast also guards against lag by taking $\max(\hat{R}_{t+1},\; R_t + 0.5\,m)$.

### Step 3: Concurrency & Capacity Sizing (Little's Law)

Using Little's Law ($L = \lambda W$) plus active queue drain demand:

$$\text{Required Concurrency} = \big(\hat{R}_{t+1} \times \bar{d}_{\text{exec}}\big) + \big(Q_t \times \bar{d}_{\text{exec}}\big)$$

$$\text{Required Capacity} = \operatorname{clamp}\!\left(\left\lceil \frac{\text{Required Concurrency}}{U_{\text{target}}} \right\rceil,\; C_{\min},\; C_{\max}\right)$$

where $\bar{d}_{\text{exec}}$ is average execution duration in seconds, $Q_t$ is current queue length, and $U_{\text{target}}$ is target utilization (default `0.70`).

### Step 4: Asymmetric Stabilization

- **Proactive Scale-Up**: If `Required Capacity > Current Capacity` (and scale-up cooldown has elapsed), the controller scales directly to `Required Capacity` in a single step, pre-warming provisioned slots before the queue overflows.
- **Gradual Stabilized Scale-Down**: If `Required Capacity < Current Capacity` and the queue is empty, the controller waits for `scale_down_stabilization_ticks` consecutive low-demand ticks and `scale_down_cooldown_s`, then scales down half of the excess gap (`ceil(gap * 0.5)`). This prevents premature down-scaling and oscillation during bursty traffic.

### Honest Limitations

- EMA + linear trend is a **statistical forecasting heuristic**, not a trained neural network or seasonal ARIMA model; it reacts rapidly once a trend begins but cannot predict unannounced external events (e.g., an instantaneous flash sale with zero prior ramp) before the first tick arrives.
- Capacity sizing assumes request execution durations remain reasonably close to the configured mean.
