import React from 'react';
import type { LucideIcon } from 'lucide-react';

interface MetricCardProps {
  label: string;
  value: string | number;
  subtext?: string;
  icon: LucideIcon;
  accent?: 'blue' | 'purple' | 'emerald' | 'amber' | 'rose' | 'cyan';
}

const ACCENT_MAP: Record<NonNullable<MetricCardProps['accent']>, string> = {
  blue: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
  purple: 'text-purple-400 bg-purple-500/10 border-purple-500/20',
  emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
  amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
  rose: 'text-rose-400 bg-rose-500/10 border-rose-500/20',
  cyan: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/20',
};

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  subtext,
  icon: Icon,
  accent = 'blue',
}) => {
  return (
    <div className="rounded-xl border border-slate-800/80 bg-[#0d1424] p-4 shadow-sm transition-colors hover:border-slate-700/80">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
          <p className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-100">{value}</p>
        </div>
        <div className={`rounded-lg border p-2 ${ACCENT_MAP[accent]}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
      {subtext && <p className="mt-2 text-xs text-slate-400">{subtext}</p>}
    </div>
  );
};
