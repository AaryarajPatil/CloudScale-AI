import React from 'react';
import { Play, Pause, Square, RotateCcw, Wifi, WifiOff } from 'lucide-react';
import type { MetricsSummary } from '../types/api';

interface TopBarProps {
  summary: MetricsSummary | null;
  connected: boolean;
  onStart: () => void;
  onPause: () => void;
  onResume: () => void;
  onStop: () => void;
  onReset: () => void;
}

const STATUS_STYLE: Record<string, string> = {
  running: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  paused: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  completed: 'bg-blue-500/15 text-blue-400 border-blue-500/30',
  stopped: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  idle: 'bg-slate-700/40 text-slate-300 border-slate-600/40',
};

export const TopBar: React.FC<TopBarProps> = ({
  summary,
  connected,
  onStart,
  onPause,
  onResume,
  onStop,
  onReset,
}) => {
  const status = summary?.status ?? 'idle';
  const strategy = summary?.strategy ?? 'predictive';

  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 bg-[#0b1120]/90 px-6 py-3.5 backdrop-blur">
      <div className="flex flex-wrap items-center gap-3">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium capitalize ${
            STATUS_STYLE[status] ?? STATUS_STYLE.idle
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              status === 'running' ? 'animate-pulse bg-emerald-400' : 'bg-current'
            }`}
          />
          {status}
        </span>

        <span className="inline-flex items-center rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-1 text-xs font-medium text-purple-300">
          Strategy: {strategy === 'predictive' ? 'Intelligent Predictive (EMA)' : 'Traditional Reactive'}
        </span>

        {summary && (
          <span className="text-xs text-slate-400">
            Progress:{' '}
            <strong className="font-mono text-slate-200">
              {summary.elapsed_seconds}s / {summary.duration_seconds}s
            </strong>
          </span>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div
          className={`mr-2 inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs ${
            connected ? 'text-emerald-400' : 'text-amber-400'
          }`}
          title="WebSocket live telemetry link"
        >
          {connected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          <span>{connected ? 'Live Stream' : 'Reconnecting'}</span>
        </div>

        {status === 'paused' ? (
          <button
            onClick={onResume}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
          >
            <Play className="h-3.5 w-3.5" />
            Resume
          </button>
        ) : (
          <button
            onClick={onStart}
            disabled={status === 'running'}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            Start
          </button>
        )}

        <button
          onClick={onPause}
          disabled={status !== 'running'}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Pause className="h-3.5 w-3.5" />
          Pause
        </button>

        <button
          onClick={onStop}
          disabled={status !== 'running' && status !== 'paused'}
          className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Square className="h-3.5 w-3.5" />
          Stop
        </button>

        <button
          onClick={onReset}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset
        </button>
      </div>
    </header>
  );
};
