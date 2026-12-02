import React, { useEffect, useState } from 'react';
import { BarChart3, GitCompare, Play } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import type { ComparisonResult, SimulationConfig, WorkloadScenario } from '../types/api';

interface ComparisonPageProps {
  simConfig: SimulationConfig;
}

export const ComparisonPage: React.FC<ComparisonPageProps> = ({ simConfig }) => {
  const [scenario, setScenario] = useState<WorkloadScenario>(simConfig.scenario);
  const [baseRps, setBaseRps] = useState<number>(simConfig.base_rps);
  const [peakRps, setPeakRps] = useState<number>(simConfig.peak_rps);
  const [duration, setDuration] = useState<number>(simConfig.duration_seconds);
  const [seed, setSeed] = useState<number>(simConfig.seed ?? 42);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<ComparisonResult | null>(null);
  const [savedList, setSavedList] = useState<ComparisonResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getComparisonResults()
      .then((items) => {
        setSavedList(items);
        if (items.length > 0 && !result) {
          setResult(items[0]);
        }
      })
      .catch(() => {});
  }, [result]);

  const handleRunComparison = async () => {
    setRunning(true);
    setError(null);
    try {
      const cfg: SimulationConfig = {
        ...simConfig,
        scenario,
        base_rps: baseRps,
        peak_rps: peakRps,
        duration_seconds: duration,
        seed,
      };
      const res = await api.runComparison(cfg);
      setResult(res);
      setSavedList((prev) => [res, ...prev.slice(0, 9)]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Comparison failed');
    } finally {
      setRunning(false);
    }
  };

  // Merge reactive & predictive timelines by sim_time_s for side-by-side charting
  const mergedTimeline =
    result?.reactive.timeline.map((rPoint, idx) => {
      const pPoint = result.predictive.timeline[idx];
      return {
        sim_time_s: rPoint.sim_time_s,
        incoming_rps: rPoint.incoming_rps,
        reactive_capacity: rPoint.available_capacity,
        predictive_capacity: pPoint?.available_capacity ?? 0,
        reactive_queue: rPoint.queue_length,
        predictive_queue: pPoint?.queue_length ?? 0,
        reactive_p95: rPoint.p95_latency_ms,
        predictive_p95: pPoint?.p95_latency_ms ?? 0,
      };
    }) ?? [];

  const barSummaryData = result
    ? [
        {
          metric: 'Avg Latency (ms)',
          Reactive: result.reactive.avg_latency_ms,
          Predictive: result.predictive.avg_latency_ms,
        },
        {
          metric: 'P95 Latency (ms)',
          Reactive: result.reactive.p95_latency_ms,
          Predictive: result.predictive.p95_latency_ms,
        },
        {
          metric: 'Queue Wait (ms)',
          Reactive: result.reactive.avg_queue_wait_ms,
          Predictive: result.predictive.avg_queue_wait_ms,
        },
      ]
    : [];

  const formatDelta = (pct: number | null | undefined) => {
    if (pct === null || pct === undefined) return 'N/A (0 baseline)';
    const sign = pct > 0 ? '+' : '';
    return `${sign}${pct.toFixed(1)}%`;
  };

  return (
    <div className="space-y-6">
      {/* Controls */}
      <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <GitCompare className="h-4 w-4 text-purple-400" />
            <div>
              <h2 className="text-sm font-semibold text-slate-100">
                Reactive vs Intelligent Predictive Comparison
              </h2>
              <p className="text-xs text-slate-400">
                Runs both controllers deterministically on the exact same workload and random seed.
              </p>
            </div>
          </div>

          <button
            onClick={handleRunComparison}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2 text-xs font-semibold text-white shadow-md hover:opacity-90 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? 'Running Benchmark...' : 'Run Comparison'}
          </button>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          <label className="block">
            <span className="text-xs text-slate-400">Scenario</span>
            <select
              value={scenario}
              onChange={(e) => setScenario(e.target.value as WorkloadScenario)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
            >
              <option value="sudden_spike">Sudden Spike</option>
              <option value="gradual_increase">Gradual Increase</option>
              <option value="bursty">Bursty Traffic</option>
              <option value="normal">Normal Traffic</option>
              <option value="low">Low Traffic</option>
              <option value="extreme_overload">Extreme Overload</option>
              <option value="custom">Custom</option>
            </select>
          </label>
          <label className="block">
            <span className="text-xs text-slate-400">Base RPS</span>
            <input
              type="number"
              value={baseRps}
              onChange={(e) => setBaseRps(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
          <label className="block">
            <span className="text-xs text-slate-400">Peak RPS</span>
            <input
              type="number"
              value={peakRps}
              onChange={(e) => setPeakRps(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
          <label className="block">
            <span className="text-xs text-slate-400">Duration (s)</span>
            <input
              type="number"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
          <label className="block">
            <span className="text-xs text-slate-400">Random Seed</span>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
            />
          </label>
        </div>

        {error && (
          <p className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 p-2 text-xs text-rose-300">
            {error}
          </p>
        )}
      </div>

      {result && (
        <>
          <div className="rounded-xl border border-purple-500/25 bg-purple-950/20 p-4 text-sm text-slate-200">
            {result.summary}
          </div>

          {/* Comparison Table */}
          <div className="overflow-hidden rounded-xl border border-slate-800/80 bg-[#0d1424]">
            <div className="border-b border-slate-800 px-5 py-3">
              <h3 className="text-sm font-semibold text-slate-100">
                Performance Comparison Summary (Seed: {result.seed}, Scenario: {result.scenario})
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 bg-[#090e1a] text-slate-400">
                    <th className="px-4 py-3">Metric</th>
                    <th className="px-4 py-3">Traditional Reactive</th>
                    <th className="px-4 py-3">Intelligent Predictive</th>
                    <th className="px-4 py-3">Improvement (vs Reactive)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70 text-slate-200">
                  <tr>
                    <td className="px-4 py-3 font-medium">Average Latency</td>
                    <td className="px-4 py-3 font-mono">
                      {result.reactive.avg_latency_ms.toFixed(1)} ms
                    </td>
                    <td className="px-4 py-3 font-mono text-purple-300">
                      {result.predictive.avg_latency_ms.toFixed(1)} ms
                    </td>
                    <td className="px-4 py-3 font-mono text-emerald-400">
                      {formatDelta(result.improvements.avg_latency_pct)} reduction
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-3 font-medium">P95 Latency</td>
                    <td className="px-4 py-3 font-mono">
                      {result.reactive.p95_latency_ms.toFixed(1)} ms
                    </td>
                    <td className="px-4 py-3 font-mono text-purple-300">
                      {result.predictive.p95_latency_ms.toFixed(1)} ms
                    </td>
                    <td className="px-4 py-3 font-mono text-emerald-400">
                      {formatDelta(result.improvements.p95_latency_pct)} reduction
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-3 font-medium">Avg Queue Waiting Time</td>
                    <td className="px-4 py-3 font-mono">
                      {result.reactive.avg_queue_wait_ms.toFixed(1)} ms
                    </td>
                    <td className="px-4 py-3 font-mono text-purple-300">
                      {result.predictive.avg_queue_wait_ms.toFixed(1)} ms
                    </td>
                    <td className="px-4 py-3 font-mono text-emerald-400">
                      {formatDelta(result.improvements.queue_wait_pct)} reduction
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-3 font-medium">Failed Requests</td>
                    <td className="px-4 py-3 font-mono text-rose-300">
                      {result.reactive.failed_requests}
                    </td>
                    <td className="px-4 py-3 font-mono text-emerald-300">
                      {result.predictive.failed_requests}
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {formatDelta(result.improvements.failed_requests_pct)}
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-3 font-medium">Cold Starts</td>
                    <td className="px-4 py-3 font-mono">{result.reactive.cold_starts}</td>
                    <td className="px-4 py-3 font-mono text-purple-300">
                      {result.predictive.cold_starts}
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {formatDelta(result.improvements.cold_starts_pct)}
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-3 font-medium">Total Scaling Events</td>
                    <td className="px-4 py-3 font-mono">{result.reactive.total_scaling_events}</td>
                    <td className="px-4 py-3 font-mono">
                      {result.predictive.total_scaling_events}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-400">Adaptive sizing</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-3 font-medium">Avg Capacity Utilization</td>
                    <td className="px-4 py-3 font-mono">
                      {(result.reactive.avg_utilization * 100).toFixed(1)}%
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {(result.predictive.avg_utilization * 100).toFixed(1)}%
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-400">Target-aligned</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-3 font-medium">Estimated Cost (Local Estimate)</td>
                    <td className="px-4 py-3 font-mono">
                      ${result.reactive.estimated_cost_usd.toFixed(5)}
                    </td>
                    <td className="px-4 py-3 font-mono">
                      ${result.predictive.estimated_cost_usd.toFixed(5)}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-400">
                      {formatDelta(result.improvements.cost_diff_pct)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Charts */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
              <h3 className="mb-3 text-sm font-semibold text-slate-100">
                Provisioned Capacity Over Time
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={mergedTimeline}>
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
                      dataKey="reactive_capacity"
                      name="Reactive Capacity"
                      stroke="#3b82f6"
                      strokeWidth={2}
                      dot={false}
                    />
                    <Line
                      type="stepAfter"
                      dataKey="predictive_capacity"
                      name="Predictive Capacity"
                      stroke="#a855f7"
                      strokeWidth={2.5}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
              <h3 className="mb-3 text-sm font-semibold text-slate-100">
                Queue Depth Comparison
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={mergedTimeline}>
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
                      dataKey="reactive_queue"
                      name="Reactive Queue"
                      stroke="#f59e0b"
                      strokeWidth={2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="predictive_queue"
                      name="Predictive Queue"
                      stroke="#10b981"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5 xl:col-span-2">
              <div className="mb-3 flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-blue-400" />
                <h3 className="text-sm font-semibold text-slate-100">
                  Latency & Queue Wait Comparison (ms)
                </h3>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={barSummaryData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="metric" stroke="#64748b" />
                    <YAxis stroke="#64748b" />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0b1120',
                        borderColor: '#334155',
                        borderRadius: '0.5rem',
                      }}
                    />
                    <Legend />
                    <Bar dataKey="Reactive" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Predictive" fill="#a855f7" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}

      {savedList.length > 1 && (
        <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-4">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Saved Comparison History
          </h3>
          <div className="flex flex-wrap gap-2">
            {savedList.map((item) => (
              <button
                key={item.id}
                onClick={() => setResult(item)}
                className={`rounded-lg border px-3 py-1.5 text-xs ${
                  result?.id === item.id
                    ? 'border-purple-500 bg-purple-500/15 text-purple-200'
                    : 'border-slate-800 bg-[#090e1a] text-slate-400 hover:text-slate-200'
                }`}
              >
                {item.scenario} (seed {item.seed}) — P95: {item.predictive.p95_latency_ms.toFixed(0)}ms
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
