export type ScalingStrategy = 'reactive' | 'predictive';

export type WorkloadScenario =
  | 'normal'
  | 'sudden_spike'
  | 'gradual_increase'
  | 'bursty'
  | 'low'
  | 'extreme_overload'
  | 'custom';

export type SimulationStatus = 'idle' | 'running' | 'paused' | 'completed' | 'stopped';

export type ScalingDirection = 'scale_up' | 'scale_down' | 'no_change';

export interface SimulationConfig {
  scenario: WorkloadScenario;
  base_rps: number;
  peak_rps: number;
  duration_seconds: number;
  avg_execution_ms: number;
  timeout_ms: number;
  max_queue_size: number;
  cold_start_ms: number;
  memory_mb: number;
  seed: number | null;
  playback_delay_ms: number;
}

export interface ScalingConfig {
  strategy: ScalingStrategy;
  min_capacity: number;
  max_capacity: number;
  initial_capacity: number;
  target_utilization: number;
  reactive_upper_threshold: number;
  reactive_lower_threshold: number;
  reactive_scale_up_step: number;
  reactive_scale_down_step: number;
  scale_up_cooldown_s: number;
  scale_down_cooldown_s: number;
  ema_alpha: number;
  forecast_window: number;
  trend_weight: number;
  scale_down_stabilization_ticks: number;
  provisioned_concurrency_enabled: boolean;
}

export interface CostBreakdown {
  is_estimate: boolean;
  currency: string;
  request_cost: number;
  compute_cost: number;
  provisioned_concurrency_cost: number;
  total_estimated_cost: number;
  total_gb_seconds: number;
  memory_mb: number;
}

export interface MetricPoint {
  tick: number;
  sim_time_s: number;
  timestamp: string;
  incoming_rps: number;
  predicted_rps: number;
  completed_requests: number;
  failed_requests: number;
  active_concurrency: number;
  available_capacity: number;
  required_capacity: number;
  queue_length: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  avg_queue_wait_ms: number;
  cold_starts: number;
  utilization: number;
  estimated_cost_usd: number;
}

export interface ScalingEvent {
  id?: number | null;
  run_id?: string | null;
  tick: number;
  sim_time_s: number;
  timestamp: string;
  strategy: ScalingStrategy;
  previous_capacity: number;
  new_capacity: number;
  direction: ScalingDirection;
  trigger: string;
  predicted_workload_rps: number;
  actual_workload_rps: number;
  utilization: number;
  queue_length: number;
  reason: string;
}

export interface MetricsSummary {
  run_id: string | null;
  mode: string;
  status: SimulationStatus;
  strategy: ScalingStrategy;
  scenario: WorkloadScenario;
  elapsed_seconds: number;
  duration_seconds: number;
  total_requests: number;
  successful_requests: number;
  failed_requests: number;
  current_rps: number;
  predicted_rps: number;
  active_concurrency: number;
  available_capacity: number;
  required_capacity: number;
  queue_length: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  avg_queue_wait_ms: number;
  cold_starts: number;
  utilization: number;
  total_scaling_events: number;
  last_scaling_reason: string;
  cost: CostBreakdown;
  history: MetricPoint[];
}

export interface ScalingStatusResponse {
  strategy: ScalingStrategy;
  current_capacity: number;
  predicted_workload_rps: number;
  required_capacity: number;
  utilization: number;
  cooldown_remaining_s: number;
  last_decision_reason: string;
  config: ScalingConfig;
}

export interface ComparisonMetrics {
  strategy: ScalingStrategy;
  total_requests: number;
  successful_requests: number;
  failed_requests: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  avg_queue_wait_ms: number;
  max_queue_length: number;
  total_scaling_events: number;
  cold_starts: number;
  avg_utilization: number;
  estimated_cost_usd: number;
  timeline: MetricPoint[];
  events: ScalingEvent[];
}

export interface ComparisonResult {
  id: string;
  created_at: string;
  scenario: WorkloadScenario;
  seed: number | null;
  duration_seconds: number;
  reactive: ComparisonMetrics;
  predictive: ComparisonMetrics;
  improvements: Record<string, number | null>;
  summary: string;
}

export interface PricingConfig {
  currency: string;
  note: string;
  request_cost_per_million: number;
  gb_second_cost: number;
  provisioned_concurrency_gb_second_cost: number;
  default_memory_mb: number;
  cold_start_overhead_ms: number;
}

export interface AWSStatus {
  mode: string;
  aws_configured: boolean;
  region: string;
  function_name: string;
  sqs_configured: boolean;
  scaling_configured: boolean;
  message: string;
}
