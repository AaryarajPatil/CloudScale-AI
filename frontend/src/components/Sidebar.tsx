import React from 'react';
import {
  Activity,
  BarChart3,
  Cpu,
  History,
  LayoutDashboard,
  PlaySquare,
  Cloud,
} from 'lucide-react';

export type NavTab = 'overview' | 'simulator' | 'controller' | 'events' | 'comparison';

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  mode: string;
}

const NAV_ITEMS: { id: NavTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'overview', label: 'Overview Dashboard', icon: LayoutDashboard },
  { id: 'simulator', label: 'Workload Simulator', icon: PlaySquare },
  { id: 'controller', label: 'Auto-Scaling Controller', icon: Cpu },
  { id: 'events', label: 'Scaling Event History', icon: History },
  { id: 'comparison', label: 'Performance Comparison', icon: BarChart3 },
];

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, onSelect, mode }) => {
  return (
    <aside className="flex w-full flex-col border-b border-slate-800/80 bg-[#090e1a] lg:w-64 lg:border-b-0 lg:border-r">
      <div className="flex items-center gap-3 border-b border-slate-800/80 px-5 py-4">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-purple-600 shadow-lg shadow-blue-500/20">
          <Activity className="h-5 w-5 text-white" />
        </div>
        <div>
          <h1 className="text-sm font-bold tracking-wide text-slate-100">CloudPulse AI</h1>
          <p className="text-[11px] text-slate-400">Serverless Auto-Scaler</p>
        </div>
      </div>

      <nav className="flex flex-row gap-1 overflow-x-auto p-3 lg:flex-1 lg:flex-col">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`flex shrink-0 items-center gap-3 rounded-lg px-3.5 py-2.5 text-left text-sm font-medium transition-all ${
                active
                  ? 'bg-gradient-to-r from-blue-600/20 to-purple-600/15 text-blue-300 ring-1 ring-blue-500/30'
                  : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
              }`}
            >
              <Icon className={`h-4 w-4 ${active ? 'text-blue-400' : 'text-slate-400'}`} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="hidden border-t border-slate-800/80 p-4 lg:block">
        <div className="rounded-lg border border-slate-800 bg-[#0d1424] p-3">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
            <Cloud className="h-3.5 w-3.5 text-purple-400" />
            <span>Execution Mode</span>
          </div>
          <p className="mt-1 font-mono text-xs text-emerald-400">{mode}</p>
          <p className="mt-1 text-[11px] text-slate-500">
            Zero AWS credentials required in local simulation mode.
          </p>
        </div>
      </div>
    </aside>
  );
};
