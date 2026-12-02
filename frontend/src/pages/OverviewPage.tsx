import React from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  DollarSign,
  Gauge,
  Layers,
  ListOrdered,
  Server,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { MetricCard } from '../components/MetricCard';
import type { MetricsSummary, ScalingStatusResponse } from '../types/api';

interface OverviewPageProps {
  summary: MetricsSummary | null;
  scalingStatus: ScalingStatusResponse | null;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ summary, scalingStatus }) => {
  const history = summary?.history ?? [];

  return (
    <div className="space-y-6">
      {/* Decision Banner */}
      <div className="rounded-xl border border-blue-500/25 bg-gradient-to-r from-blue-950/50 via-[#0d1424] to-purple-950/40 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-blue-400" />
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-300">
              Latest Controller Decision
            </span>
          </div>
          <span className="font-mono text-xs text-slate-400">
            Capacity: {summary?.available_capacity ?? 0} slots | Required:{' '}
            {summary?.required_capacity ?? 0} slots | Utilization:{' '}
            {((summary?.utilization ?? 0) * 100).toFixed(1)}%
          </span>
        </div>
        <p className="mt-2 text-sm text-slate-200">
          {scalingStatus?.last_decision_reason ??
            summary?.last_scaling_reason ??
            'Start a simulation to observe live auto-scaling telemetry.'}
        </p>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <MetricCard
          label="Total Requests"
          value={summary?.total_requests.toLocaleString() ?? '0'}
          subtext={`${summary?.current_rps.toFixed(1) ?? '0.0'} RPS current`}
          icon={Activity}
          accent="blue"
        />
        <MetricCard
          label="Successful"
          value={summary?.successful_requests.toLocaleString() ?? '0'}
          subtext={`Failed: ${summary?.failed_requests.toLocaleString() ?? '0'}`}
          icon={CheckCircle2}
          accent="emerald"
        />
        <MetricCard
          label="Active / Capacity"
          value={`${summary?.active_concurrency.toFixed(1) ?? '0.0'} / ${
            summary?.available_capacity ?? 0
          }`}
          subtext={`Utilization: ${((summary?.utilization ?? 0) * 100).toFixed(1)}%`}
          icon={Server}
          accent="purple"
        />
        <MetricCard
          label="Queue Length"
          value={summary?.queue_length ?? 0}
          subtext={`Avg Wait: ${summary?.avg_queue_wait_ms.toFixed(1) ?? '0.0'} ms`}
          icon={ListOrdered}
          accent={summary && summary.queue_length > 20 ? 'amber' : 'cyan'}
        />
        <MetricCard
          label="Estimated Cost"
          value={`$${(summary?.cost.total_estimated_cost ?? 0).toFixed(5)}`}
          subtext="Local Simulation Estimate"
          icon={DollarSign}
          accent="emerald"
        />
      </div>

      {/* Secondary KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Avg Latency"
          value={`${summary?.avg_latency_ms.toFixed(1) ?? '0.0'} ms`}
          subtext="End-to-end (queue + cold + exec)"
          icon={Clock}
          accent="blue"
        />
        <MetricCard
          label="P95 Latency"
          value={`${summary?.p95_latency_ms.toFixed(1) ?? '0.0'} ms`}
          subtext="95th percentile response time"
          icon={Gauge}
          accent="purple"
        />
        <MetricCard
          label="Cold Starts"
          value={summary?.cold_starts ?? 0}
          subtext="Unwarmed container initializations"
          icon={Zap}
          accent="amber"
        />
        <MetricCard
          label="Failed Requests"
          value={summary?.failed_requests ?? 0}
          subtext={`Scaling Events: ${summary?.total_scaling_events ?? 0}`}
          icon={AlertTriangle}
          accent={summary && summary.failed_requests > 0 ? 'rose' : 'cyan'}
        />
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* Incoming vs Predicted RPS */}
        <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Incoming Request Rate vs Predicted Workload
              </h3>
              <p className="text-xs text-slate-400">Requests per second (actual vs EMA forecast)</p>
            </div>
            <Layers className="h-4 w-4 text-blue-400" />
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={history}>
                <defs>
                  <linearGradient id="rpsFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="sim_time_s" stroke="#64748b" tickFormatter={(v) => `${v}s`} />
                <YAxis stroke="#64748b" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0b1120',
                    borderColor: '#334155',
                    borderRadius: '0.5rem',
                  }}
                />
                <Legend />
                <Area
                  type="monotone"
                  dataKey="incoming_rps"
                  name="Incoming RPS"
                  stroke="#3b82f6"
                  fill="url(#rpsFill)"
                  strokeWidth={2}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="predicted_rps"
                  name="Predicted RPS"
                  stroke="#a855f7"
                  strokeWidth={2}
                  dot={false}
                  strokeDasharray="4 4"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Active Concurrency & Capacity */}
        <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Active Concurrency & Provisioned Capacity
              </h3>
              <p className="text-xs text-slate-400">
                Execution slots allocated vs concurrent active workers
              </p>
            </div>
            <Server className="h-4 w-4 text-purple-400" />
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="sim_time_s" stroke="#64748b" tickFormatter={(v) => `${v}s`} />
                <YAxis stroke="#64748b" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0b1120',
                    borderColor: '#334155',
                    borderRadius: '0.5rem',
                  }}
                />
                <Legend />
                <Line
                  type="stepAfter"
                  dataKey="available_capacity"
                  name="Available Capacity"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="active_concurrency"
                  name="Active Concurrency"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="stepAfter"
                  dataKey="required_capacity"
                  name="Required Capacity"
                  stroke="#f59e0b"
                  strokeDasharray="3 3"
                  strokeWidth={1.5}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Queue Length */}
        <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-100">Request Queue Depth</h3>
            <p className="text-xs text-slate-400">Queued requests awaiting execution slots</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={history}>
                <defs>
                  <linearGradient id="queueFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="sim_time_s" stroke="#64748b" tickFormatter={(v) => `${v}s`} />
                <YAxis stroke="#64748b" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0b1120',
                    borderColor: '#334155',
                    borderRadius: '0.5rem',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="queue_length"
                  name="Queue Length"
                  stroke="#f59e0b"
                  fill="url(#queueFill)"
                  strokeWidth={2}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Response Latency */}
        <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-100">Response Latency (ms)</h3>
            <p className="text-xs text-slate-400">Average and P95 request latency per tick</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="sim_time_s" stroke="#64748b" tickFormatter={(v) => `${v}s`} />
                <YAxis stroke="#64748b" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0b1120',
                    borderColor: '#334155',
                    borderRadius: '0.5rem',
                  }}
                />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="avg_latency_ms"
                  name="Avg Latency (ms)"
                  stroke="#60a5fa"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="p95_latency_ms"
                  name="P95 Latency (ms)"
                  stroke="#f43f5e"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
