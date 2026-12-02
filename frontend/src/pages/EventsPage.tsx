import React, { useEffect, useState } from 'react';
import { ArrowDownRight, ArrowUpRight, Filter, History } from 'lucide-react';
import { api } from '../services/api';
import type { ScalingDirection, ScalingEvent } from '../types/api';

interface EventsPageProps {
  liveEvents: ScalingEvent[];
}

export const EventsPage: React.FC<EventsPageProps> = ({ liveEvents }) => {
  const [directionFilter, setDirectionFilter] = useState<'all' | ScalingDirection>('all');
  const [scope, setScope] = useState<'current' | 'all_runs'>('current');
  const [events, setEvents] = useState<ScalingEvent[]>([]);

  useEffect(() => {
    const dir = directionFilter === 'all' ? undefined : directionFilter;
    api
      .getScalingEvents(dir, scope === 'current')
      .then(setEvents)
      .catch(() => {
        if (scope === 'current') {
          setEvents(
            liveEvents.filter((e) => directionFilter === 'all' || e.direction === directionFilter),
          );
        }
      });
  }, [directionFilter, scope, liveEvents]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800/80 bg-[#0d1424] p-4">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-blue-400" />
          <h2 className="text-sm font-semibold text-slate-100">Scaling Event History</h2>
          <span className="rounded-full bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
            {events.length} events
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-[#090e1a] p-1 text-xs">
            <button
              onClick={() => setScope('current')}
              className={`rounded-md px-2.5 py-1 ${
                scope === 'current' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Current Run
            </button>
            <button
              onClick={() => setScope('all_runs')}
              className={`rounded-md px-2.5 py-1 ${
                scope === 'all_runs' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              All Persisted (SQLite)
            </button>
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-[#090e1a] p-1 text-xs">
            <Filter className="mx-1.5 h-3.5 w-3.5 text-slate-400" />
            {(['all', 'scale_up', 'scale_down'] as const).map((f) => (
              <button
                key={f}
                onClick={() => setDirectionFilter(f)}
                className={`rounded-md px-2.5 py-1 capitalize ${
                  directionFilter === f
                    ? 'bg-purple-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {f.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-800/80 bg-[#0d1424]">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-[#090e1a] text-slate-400">
                <th className="px-4 py-3">Timestamp / Sim Time</th>
                <th className="px-4 py-3">Strategy</th>
                <th className="px-4 py-3">Prev → New</th>
                <th className="px-4 py-3">Direction</th>
                <th className="px-4 py-3">Trigger</th>
                <th className="px-4 py-3">Predicted RPS</th>
                <th className="px-4 py-3">Reason for Scaling</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {events.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    No scaling events match the selected filter yet. Run a simulation to generate
                    scaling activity.
                  </td>
                </tr>
              ) : (
                events.map((ev, idx) => {
                  const isUp = ev.direction === 'scale_up';
                  return (
                    <tr key={ev.id ?? `${ev.run_id}-${ev.tick}-${idx}`} className="hover:bg-slate-800/30">
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-slate-300">
                        <div>t+{ev.sim_time_s}s</div>
                        <div className="text-[10px] text-slate-500">
                          {new Date(ev.timestamp).toLocaleTimeString()}
                        </div>
                      </td>
                      <td className="px-4 py-3 capitalize text-slate-300">{ev.strategy}</td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono font-semibold text-slate-100">
                        {ev.previous_capacity} → {ev.new_capacity}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
                            isUp
                              ? 'bg-emerald-500/15 text-emerald-400'
                              : 'bg-amber-500/15 text-amber-400'
                          }`}
                        >
                          {isUp ? (
                            <ArrowUpRight className="h-3 w-3" />
                          ) : (
                            <ArrowDownRight className="h-3 w-3" />
                          )}
                          {isUp ? 'Scale Up' : 'Scale Down'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-300">{ev.trigger}</td>
                      <td className="px-4 py-3 font-mono text-purple-300">
                        {ev.predicted_workload_rps.toFixed(1)} RPS
                      </td>
                      <td className="max-w-md px-4 py-3 text-slate-300">{ev.reason}</td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
