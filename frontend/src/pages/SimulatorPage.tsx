import React, { useEffect, useState } from 'react';
import { Play, Pause, Square, RotateCcw, Sliders, Database } from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import type { MetricsSummary, SimulationConfig, WorkloadScenario } from '../types/api';

interface SimulatorPageProps {
  summary: MetricsSummary | null;
  simConfig: SimulationConfig;
  setSimConfig: React.Dispatch<React.SetStateAction<SimulationConfig>>;
  onRefresh: () => void;
}

const SCENARIOS: { id: WorkloadScenario; label: string; desc: string; base: number; peak: number }[] = [
  {
    id: 'normal',
    label: 'Normal Traffic',
    desc: 'Steady moderate traffic with gentle sinusoidal variation.',
    base: 25,
    peak: 35,
  },
  {
    id: 'sudden_spike',
    label: 'Sudden Traffic Spike',
    desc: 'Calm baseline interrupted by an abrupt high-volume traffic surge.',
    base: 20,
    peak: 130,
  },
  {
    id: 'gradual_increase',
    label: 'Gradual Traffic Increase',
    desc: 'Continuous upward ramp testing proactive forecasting.',
    base: 15,
    peak: 110,
  },
  {
    id: 'bursty',
    label: 'Bursty Traffic',
    desc: 'Repeated oscillating bursts and quiet troughs.',
    base: 15,
    peak: 120,
  },
  {
    id: 'low',
    label: 'Low Traffic',
    desc: 'Minimal load to demonstrate scale-down and cost savings.',
    base: 6,
    peak: 10,
  },
  {
    id: 'extreme_overload',
    label: 'Extreme Overload',
    desc: 'Sustained saturation exceeding normal ceilings to test queue limits.',
    base: 30,
    peak: 160,
  },
  {
    id: 'custom',
    label: 'Custom Workload',
    desc: 'User-defined wave oscillating between Base RPS and Peak RPS.',
    base: 20,
    peak: 100,
  },
];

export const SimulatorPage: React.FC<SimulatorPageProps> = ({
  summary,
  simConfig,
  setSimConfig,
  onRefresh,
}) => {
  const [recentRuns, setRecentRuns] = useState<MetricsSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    api
      .getRecentRuns()
      .then(setRecentRuns)
      .catch(() => {});
  }, [summary?.status]);

  const handleScenarioSelect = (sc: (typeof SCENARIOS)[number]) => {
    setSimConfig((prev) => ({
      ...prev,
      scenario: sc.id,
      base_rps: sc.base,
      peak_rps: sc.peak,
    }));
  };

  const runAction = async (fn: () => Promise<unknown>, label: string) => {
    setBusy(true);
    setMsg(null);
    try {
      await fn();
      onRefresh();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : `${label} failed`);
    } finally {
      setBusy(false);
    }
  };

  const status = summary?.status ?? 'idle';
  const history = summary?.history ?? [];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Scenario & Parameter Controls */}
        <div className="space-y-5 rounded-xl border border-slate-800/80 bg-[#0d1424] p-5 xl:col-span-1">
          <div className="flex items-center gap-2">
            <Sliders className="h-4 w-4 text-blue-400" />
            <h2 className="text-sm font-semibold text-slate-100">Workload Scenario & Config</h2>
          </div>

          <div className="grid grid-cols-1 gap-2">
            {SCENARIOS.map((sc) => {
              const selected = simConfig.scenario === sc.id;
              return (
                <button
                  key={sc.id}
                  onClick={() => handleScenarioSelect(sc)}
                  className={`rounded-lg border p-2.5 text-left transition-all ${
                    selected
                      ? 'border-blue-500/60 bg-blue-500/10 text-slate-100'
                      : 'border-slate-800 bg-[#0b1120] text-slate-300 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold">{sc.label}</span>
                    <span className="font-mono text-[11px] text-slate-400">
                      {sc.base}-{sc.peak} RPS
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400">{sc.desc}</p>
                </button>
              );
            })}
          </div>

          <div className="grid grid-cols-2 gap-3 pt-2">
            <label className="block">
              <span className="text-xs text-slate-400">Base RPS</span>
              <input
                type="number"
                min={0}
                max={2000}
                value={simConfig.base_rps}
                onChange={(e) =>
                  setSimConfig({ ...simConfig, base_rps: Math.max(0, Number(e.target.value)) })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Peak RPS</span>
              <input
                type="number"
                min={0}
                max={5000}
                value={simConfig.peak_rps}
                onChange={(e) =>
                  setSimConfig({ ...simConfig, peak_rps: Math.max(0, Number(e.target.value)) })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Duration (s)</span>
              <input
                type="number"
                min={5}
                max={600}
                value={simConfig.duration_seconds}
                onChange={(e) =>
                  setSimConfig({
                    ...simConfig,
                    duration_seconds: Math.max(5, Math.min(600, Number(e.target.value))),
                  })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Avg Exec Time (ms)</span>
              <input
                type="number"
                min={10}
                max={10000}
                value={simConfig.avg_execution_ms}
                onChange={(e) =>
                  setSimConfig({
                    ...simConfig,
                    avg_execution_ms: Math.max(10, Number(e.target.value)),
                  })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Cold Start (ms)</span>
              <input
                type="number"
                min={0}
                max={5000}
                value={simConfig.cold_start_ms}
                onChange={(e) =>
                  setSimConfig({
                    ...simConfig,
                    cold_start_ms: Math.max(0, Number(e.target.value)),
                  })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Random Seed</span>
              <input
                type="number"
                value={simConfig.seed ?? ''}
                placeholder="42"
                onChange={(e) =>
                  setSimConfig({
                    ...simConfig,
                    seed: e.target.value === '' ? null : Number(e.target.value),
                  })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Max Queue Size</span>
              <input
                type="number"
                min={10}
                max={5000}
                value={simConfig.max_queue_size}
                onChange={(e) =>
                  setSimConfig({
                    ...simConfig,
                    max_queue_size: Math.max(10, Number(e.target.value)),
                  })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Memory (MB)</span>
              <input
                type="number"
                min={128}
                max={10240}
                step={128}
                value={simConfig.memory_mb}
                onChange={(e) =>
                  setSimConfig({
                    ...simConfig,
                    memory_mb: Math.max(128, Number(e.target.value)),
                  })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </label>
          </div>

          {msg && (
            <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-2 text-xs text-rose-300">
              {msg}
            </p>
          )}

          <div className="flex flex-wrap gap-2 pt-2">
            {status === 'paused' ? (
              <button
                disabled={busy}
                onClick={() => runAction(() => api.resumeSimulation(), 'Resume')}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
              >
                <Play className="h-3.5 w-3.5" /> Resume
              </button>
            ) : (
              <button
                disabled={busy || status === 'running'}
                onClick={() => runAction(() => api.startSimulation(simConfig), 'Start')}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" /> Start Simulation
              </button>
            )}
            <button
              disabled={busy || status !== 'running'}
              onClick={() => runAction(() => api.pauseSimulation(), 'Pause')}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-700 disabled:opacity-40"
            >
              <Pause className="h-3.5 w-3.5" /> Pause
            </button>
            <button
              disabled={busy || (status !== 'running' && status !== 'paused')}
              onClick={() => runAction(() => api.stopSimulation(), 'Stop')}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20 disabled:opacity-40"
            >
              <Square className="h-3.5 w-3.5" /> Stop
            </button>
            <button
              disabled={busy}
              onClick={() => runAction(() => api.resetSimulation(simConfig), 'Reset')}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-700"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reset
            </button>
          </div>
        </div>

        {/* Live Workload & Resulting Metrics */}
        <div className="space-y-6 xl:col-span-2">
          <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-100">
                  Generated Workload & Throughput
                </h3>
                <p className="text-xs text-slate-400">
                  Real-time request arrivals (RPS) and completed requests per tick
                </p>
              </div>
              <span className="font-mono text-xs text-slate-400">
                Run ID: {summary?.run_id ?? '—'}
              </span>
            </div>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={history}>
                  <defs>
                    <linearGradient id="simRps" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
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
                    dataKey="incoming_rps"
                    name="Incoming RPS"
                    stroke="#38bdf8"
                    fill="url(#simRps)"
                    strokeWidth={2}
                    isAnimationActive={false}
                  />
                  <Area
                    type="monotone"
                    dataKey="completed_requests"
                    name="Completed /s"
                    stroke="#10b981"
                    fillOpacity={0}
                    strokeWidth={2}
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Persisted SQLite Runs */}
          <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
            <div className="mb-3 flex items-center gap-2">
              <Database className="h-4 w-4 text-purple-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                Recent Persisted Simulation Runs (SQLite)
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2 pr-3">Run ID</th>
                    <th className="py-2 pr-3">Scenario</th>
                    <th className="py-2 pr-3">Strategy</th>
                    <th className="py-2 pr-3">Requests</th>
                    <th className="py-2 pr-3">Failed</th>
                    <th className="py-2 pr-3">P95 Latency</th>
                    <th className="py-2 pr-3">Est. Cost</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {recentRuns.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-4 text-center text-slate-500">
                        Complete or stop a simulation run to store it in SQLite.
                      </td>
                    </tr>
                  ) : (
                    recentRuns.map((r) => (
                      <tr key={r.run_id ?? Math.random()} className="text-slate-300">
                        <td className="py-2 pr-3 font-mono text-blue-300">{r.run_id}</td>
                        <td className="py-2 pr-3">{r.scenario}</td>
                        <td className="py-2 pr-3 capitalize">{r.strategy}</td>
                        <td className="py-2 pr-3">{r.total_requests}</td>
                        <td className="py-2 pr-3 text-rose-400">{r.failed_requests}</td>
                        <td className="py-2 pr-3">{r.p95_latency_ms.toFixed(1)} ms</td>
                        <td className="py-2 pr-3 font-mono">
                          ${r.cost.total_estimated_cost.toFixed(5)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
