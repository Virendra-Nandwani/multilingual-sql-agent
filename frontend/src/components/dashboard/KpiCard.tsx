import type { ReactNode } from 'react';
import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import { Card } from '../common/ui';
import { cn } from '../../utils/format';

export function KpiCard({
  label,
  value,
  subtitle,
  deltaPct,
  invertDelta = false,
  icon,
}: {
  label: string;
  value: string;
  subtitle?: string;
  deltaPct?: number | null;
  invertDelta?: boolean;
  icon?: ReactNode;
}) {
  const hasDelta = typeof deltaPct === 'number' && !Number.isNaN(deltaPct);
  const isUp = hasDelta && deltaPct >= 0;
  const isGood = hasDelta ? (invertDelta ? !isUp : isUp) : false;

  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
        {icon && (
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-slate-100 text-slate-500">
            {icon}
          </div>
        )}
      </div>
      <p className="mt-2 text-2xl font-semibold tabular-nums tracking-tight text-slate-900">
        {value}
      </p>
      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
        {hasDelta && (
          <span
            className={cn(
              'inline-flex items-center gap-0.5 font-medium tabular-nums',
              isGood ? 'text-emerald-600' : 'text-rose-600'
            )}
          >
            {isUp ? (
              <ArrowUpRight className="h-3.5 w-3.5" />
            ) : (
              <ArrowDownRight className="h-3.5 w-3.5" />
            )}
            {deltaPct >= 0 ? `+${deltaPct.toFixed(1)}%` : `${deltaPct.toFixed(1)}%`}
          </span>
        )}
        {subtitle && <span>{subtitle}</span>}
      </div>
    </Card>
  );
}
