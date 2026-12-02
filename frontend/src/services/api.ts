import type {
  AWSStatus,
  ComparisonResult,
  MetricsSummary,
  PricingConfig,
  ScalingConfig,
  ScalingDirection,
  ScalingEvent,
  ScalingStatusResponse,
  ScalingStrategy,
  SimulationConfig,
} from '../types/api';

const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () =>
    request<{ status: string; mode: string; simulation_status: string; aws_configured: boolean }>(
      '/health',
    ),
  getMetrics: () => request<MetricsSummary>('/metrics'),
  getScalingStatus: () => request<ScalingStatusResponse>('/scaling/status'),
  getScalingEvents: (direction?: ScalingDirection, currentRunOnly = false) => {
    const params = new URLSearchParams();
    if (direction) params.set('direction', direction);
    if (currentRunOnly) params.set('current_run_only', 'true');
    const qs = params.toString();
    return request<ScalingEvent[]>(`/scaling/events${qs ? `?${qs}` : ''}`);
  },
  getSimulationConfig: () => request<SimulationConfig>('/simulation/config'),
  getRecentRuns: () => request<MetricsSummary[]>('/simulation/runs'),
  startSimulation: (config?: SimulationConfig) =>
    request<MetricsSummary>('/simulation/start', {
      method: 'POST',
      body: config ? JSON.stringify(config) : undefined,
    }),
  pauseSimulation: () => request<MetricsSummary>('/simulation/pause', { method: 'POST' }),
  resumeSimulation: () => request<MetricsSummary>('/simulation/resume', { method: 'POST' }),
  stopSimulation: () => request<MetricsSummary>('/simulation/stop', { method: 'POST' }),
  resetSimulation: (config?: SimulationConfig) =>
    request<MetricsSummary>('/simulation/reset', {
      method: 'POST',
      body: config ? JSON.stringify(config) : undefined,
    }),
  setScalingStrategy: (strategy: ScalingStrategy) =>
    request<ScalingStatusResponse>('/scaling/strategy', {
      method: 'POST',
      body: JSON.stringify({ strategy }),
    }),
  updateScalingConfig: (config: ScalingConfig) =>
    request<ScalingStatusResponse>('/scaling/config', {
      method: 'POST',
      body: JSON.stringify(config),
    }),
  runComparison: (simulationConfig: SimulationConfig) =>
    request<ComparisonResult>('/comparison/run', {
      method: 'POST',
      body: JSON.stringify({ simulation_config: simulationConfig }),
    }),
  getComparisonResults: () => request<ComparisonResult[]>('/comparison/results'),
  getPricing: () => request<PricingConfig>('/pricing'),
  getAwsStatus: () => request<AWSStatus>('/aws/status'),
};
