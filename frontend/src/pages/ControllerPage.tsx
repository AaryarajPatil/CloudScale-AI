import React, { useEffect, useState } from 'react';
import { BrainCircuit, Check, Cpu, Gauge, Info, Save } from 'lucide-react';
import { api } from '../services/api';
import type {
  MetricsSummary,
  ScalingConfig,
  ScalingStatusResponse,
  ScalingStrategy,
} from '../types/api';

interface ControllerPageProps {
  summary: MetricsSummary | null;
  scalingStatus: ScalingStatusResponse | null;
  avgExecutionMs: number;
  onRefresh: () => void;
}

export const ControllerPage: React.FC<ControllerPageProps> = ({
  summary,
  scalingStatus,
  avgExecutionMs,
  onRefresh,
}) => {
  const [config, setConfig] = useState<ScalingConfig | null>(null);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (scalingStatus?.config && !config) {
      setConfig(scalingStatus.config);
    }
  }, [scalingStatus, config]);

  const activeStrategy = scalingStatus?.strategy ?? 'predictive';

  const switchStrategy = async (strategy: ScalingStrategy) => {
    setFeedback(null);
    try {
      const updated = await api.setScalingStrategy(strategy);
      setConfig(updated.config);
      setFeedback(`Switched scaling controller to ${strategy} mode.`);
      onRefresh();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Failed to switch strategy');
    }
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setSaving(true);
    setFeedback(null);
    try {
      const updated = await api.updateScalingConfig(config);
      setConfig(updated.config);
      setFeedback('Scaling configuration saved and applied to active controller.');
      onRefresh();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Invalid scaling configuration');
    } finally {
      setSaving(false);
    }
  };

  const predictedRps = scalingStatus?.predicted_workload_rps ?? 0;
  const targetUtil = config?.target_utilization ?? scalingStatus?.config.target_utilization ?? 0.7;
  const execSec = avgExecutionMs / 1000;
  const computedConcurrency = predictedRps * execSec;

  return (
    <div className="space-y-6">
      {/* Strategy Selector */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <button
          onClick={() => switchStrategy('predictive')}
          className={`rounded-xl border p-5 text-left transition-all ${
            activeStrategy === 'predictive'
              ? 'border-purple-500/70 bg-gradient-to-br from-purple-950/50 to-[#0d1424] ring-1 ring-purple-500/30'
              : 'border-slate-800 bg-[#0d1424] hover:border-slate-700'
          }`}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <BrainCircuit className="h-5 w-5 text-purple-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                Intelligent Predictive Scaling (EMA + Trend)
              </h3>
            </div>
            {activeStrategy === 'predictive' && (
              <span className="inline-flex items-center gap-1 rounded-full bg-purple-500/20 px-2.5 py-0.5 text-xs font-medium text-purple-300">
                <Check className="h-3 w-3" /> Active
              </span>
            )}
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            Forecasts upcoming RPS using an Exponential Moving Average (EMA) and short-term trend
            slope, incorporates queue backlog, and sizes capacity using Little&apos;s Law with
            gradual stabilized scale-down.
          </p>
        </button>

        <button
          onClick={() => switchStrategy('reactive')}
          className={`rounded-xl border p-5 text-left transition-all ${
            activeStrategy === 'reactive'
              ? 'border-blue-500/70 bg-gradient-to-br from-blue-950/50 to-[#0d1424] ring-1 ring-blue-500/30'
              : 'border-slate-800 bg-[#0d1424] hover:border-slate-700'
          }`}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Gauge className="h-5 w-5 text-blue-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                Traditional Reactive Scaling (Threshold Baseline)
              </h3>
            </div>
            {activeStrategy === 'reactive' && (
              <span className="inline-flex items-center gap-1 rounded-full bg-blue-500/20 px-2.5 py-0.5 text-xs font-medium text-blue-300">
                <Check className="h-3 w-3" /> Active
              </span>
            )}
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            Classic threshold-based controller: adds fixed steps when utilization exceeds the upper
            threshold (e.g., 70%) and removes steps below the lower threshold (e.g., 30%) after
            cooldowns.
          </p>
        </button>
      </div>

      {/* Live Controller Telemetry + Formula Explanation */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-blue-400" />
            <h3 className="text-sm font-semibold text-slate-100">
              Live Controller State & Decision Explanation
            </h3>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <span className="text-[11px] text-slate-400">Current Capacity</span>
              <p className="mt-1 text-lg font-semibold text-slate-100">
                {scalingStatus?.current_capacity ?? 0} slots
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <span className="text-[11px] text-slate-400">Predicted Workload</span>
              <p className="mt-1 text-lg font-semibold text-purple-300">
                {predictedRps.toFixed(1)} RPS
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <span className="text-[11px] text-slate-400">Required Capacity</span>
              <p className="mt-1 text-lg font-semibold text-emerald-300">
                {scalingStatus?.required_capacity ?? 0} slots
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <span className="text-[11px] text-slate-400">Target Utilization</span>
              <p className="mt-1 text-lg font-semibold text-slate-100">
                {(targetUtil * 100).toFixed(0)}%
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <span className="text-[11px] text-slate-400">Cooldown Remaining</span>
              <p className="mt-1 text-lg font-semibold text-amber-300">
                {scalingStatus?.cooldown_remaining_s ?? 0}s
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <span className="text-[11px] text-slate-400">Bounds (Min / Max)</span>
              <p className="mt-1 text-lg font-semibold text-slate-100">
                {config?.min_capacity ?? 2} / {config?.max_capacity ?? 80}
              </p>
            </div>
          </div>

          <div className="mt-4 rounded-lg border border-blue-500/25 bg-blue-950/20 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-blue-300">
              <Info className="h-3.5 w-3.5" />
              <span>Decision Reasoning (Generated from Simulation Telemetry)</span>
            </div>
            <p className="mt-1.5 text-sm text-slate-200">
              {scalingStatus?.last_decision_reason ??
                summary?.last_scaling_reason ??
                'No decisions recorded yet.'}
            </p>
          </div>
        </div>

        {/* Live Mathematical Breakdown */}
        <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5">
          <h3 className="text-sm font-semibold text-slate-100">
            Capacity Sizing Formula (Live Values)
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Non-ML statistical forecasting using Exponential Moving Average (EMA) and Little&apos;s
            Law concurrency calculation.
          </p>

          <div className="mt-4 space-y-3 font-mono text-xs">
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <p className="text-slate-400">1. Exponential Moving Average + Trend Forecast</p>
              <p className="mt-1 text-purple-300">
                EMA_t = α·RPS_t + (1 - α)·EMA_(t-1) | α ={' '}
                {config?.ema_alpha ?? 0.45} → Predicted = {predictedRps.toFixed(2)} RPS
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <p className="text-slate-400">2. Required Concurrency (Little&apos;s Law)</p>
              <p className="mt-1 text-blue-300">
                {predictedRps.toFixed(2)} RPS × {execSec.toFixed(2)}s ={' '}
                {computedConcurrency.toFixed(2)} concurrent slots (+ queue drain)
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#090e1a] p-3">
              <p className="text-slate-400">3. Target-Adjusted Capacity</p>
              <p className="mt-1 text-emerald-300">
                ceil(Required Concurrency / {targetUtil.toFixed(2)}) clamped to [
                {config?.min_capacity ?? 2}, {config?.max_capacity ?? 80}] ={' '}
                {scalingStatus?.required_capacity ?? 0} slots
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Configurable Parameters Form */}
      {config && (
        <form
          onSubmit={handleSaveConfig}
          className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-5"
        >
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Controller Tuning Parameters
              </h3>
              <p className="text-xs text-slate-400">
                Adjust capacity bounds, cooldown timers, EMA smoothing, and reactive thresholds.
              </p>
            </div>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              {saving ? 'Applying...' : 'Apply Parameters'}
            </button>
          </div>

          {feedback && (
            <p className="mb-4 rounded-lg border border-blue-500/30 bg-blue-500/10 p-2.5 text-xs text-blue-200">
              {feedback}
            </p>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <label className="block">
              <span className="text-xs text-slate-400">Min Capacity</span>
              <input
                type="number"
                min={1}
                value={config.min_capacity}
                onChange={(e) => setConfig({ ...config, min_capacity: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Max Capacity</span>
              <input
                type="number"
                min={1}
                value={config.max_capacity}
                onChange={(e) => setConfig({ ...config, max_capacity: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Target Utilization (0.1 - 0.95)</span>
              <input
                type="number"
                step={0.05}
                min={0.1}
                max={0.95}
                value={config.target_utilization}
                onChange={(e) =>
                  setConfig({ ...config, target_utilization: Number(e.target.value) })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">EMA Alpha (0.05 - 0.95)</span>
              <input
                type="number"
                step={0.05}
                min={0.05}
                max={0.95}
                value={config.ema_alpha}
                onChange={(e) => setConfig({ ...config, ema_alpha: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Forecast Window (ticks)</span>
              <input
                type="number"
                min={2}
                max={30}
                value={config.forecast_window}
                onChange={(e) => setConfig({ ...config, forecast_window: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Scale-Up Cooldown (s)</span>
              <input
                type="number"
                min={0}
                value={config.scale_up_cooldown_s}
                onChange={(e) =>
                  setConfig({ ...config, scale_up_cooldown_s: Number(e.target.value) })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Scale-Down Cooldown (s)</span>
              <input
                type="number"
                min={0}
                value={config.scale_down_cooldown_s}
                onChange={(e) =>
                  setConfig({ ...config, scale_down_cooldown_s: Number(e.target.value) })
                }
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#090e1a] px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-xs text-slate-400">Reactive Upper / Lower Thresholds</span>
              <div className="mt-1 flex gap-2">
                <input
                  type="number"
                  step={0.05}
                  min={0.2}
                  max={0.99}
                  value={config.reactive_upper_threshold}
                  onChange={(e) =>
                    setConfig({ ...config, reactive_upper_threshold: Number(e.target.value) })
                  }
                  className="w-1/2 rounded-lg border border-slate-700 bg-[#090e1a] px-2.5 py-1.5 text-sm text-slate-100"
                />
                <input
                  type="number"
                  step={0.05}
                  min={0.05}
                  max={0.7}
                  value={config.reactive_lower_threshold}
                  onChange={(e) =>
                    setConfig({ ...config, reactive_lower_threshold: Number(e.target.value) })
                  }
                  className="w-1/2 rounded-lg border border-slate-700 bg-[#090e1a] px-2.5 py-1.5 text-sm text-slate-100"
                />
              </div>
            </label>
          </div>

          <label className="mt-4 inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={config.provisioned_concurrency_enabled}
              onChange={(e) =>
                setConfig({ ...config, provisioned_concurrency_enabled: e.target.checked })
              }
              className="h-4 w-4 rounded border-slate-700 bg-slate-900 text-blue-500"
            />
            <span>
              Enable Provisioned Concurrency Pre-Warming (eliminates cold starts on predictive
              scale-ups)
            </span>
          </label>
        </form>
      )}
    </div>
  );
};
