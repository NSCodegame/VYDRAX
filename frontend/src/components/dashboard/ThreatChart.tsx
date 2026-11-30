/**
 * ThreatChart — Severity distribution bar chart.
 *
 * Renders a Recharts BarChart with one bar per severity level, coloured with
 * the design-token hex values from severity.ts.  A custom dark-navy tooltip
 * keeps the tactical aesthetic consistent.
 */

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import type { TooltipProps } from 'recharts';
import { getSeverityColor } from '../../utils/severity';
import { Skeleton } from '../ui';
import type { SeverityCount } from '../../types';

// ── Types ─────────────────────────────────────────────────────────────────────

interface Props {
  data: SeverityCount[];
  loading: boolean;
}

// Canonical order so the chart reads critical → informational left-to-right.
const SEVERITY_ORDER = [
  'CRITICAL',
  'HIGH',
  'MEDIUM',
  'LOW',
  'INFORMATIONAL',
] as const;

// Short display labels for the X-axis.
const SEVERITY_LABEL: Record<string, string> = {
  CRITICAL: 'CRIT',
  HIGH: 'HIGH',
  MEDIUM: 'MED',
  LOW: 'LOW',
  INFORMATIONAL: 'INFO',
};

// ── Custom tooltip ────────────────────────────────────────────────────────────

function CustomTooltip({ active, payload }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null;

  const { severity, count } = payload[0].payload as SeverityCount;
  const color = getSeverityColor(severity);

  return (
    <div className="rounded-lg border border-border bg-bg-primary px-4 py-3 shadow-xl">
      <p className="text-xs font-semibold uppercase tracking-wider" style={{ color }}>
        {severity}
      </p>
      <p className="mt-1 text-xl font-bold text-text-primary tabular-nums">
        {count}
        <span className="ml-1 text-sm font-normal text-text-secondary">
          {count === 1 ? 'incident' : 'incidents'}
        </span>
      </p>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export function ThreatChart({ data, loading }: Props) {
  if (loading) {
    return (
      <div className="flex flex-col gap-3">
        <Skeleton className="h-6 w-40" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  // Merge incoming data against the canonical order, filling gaps with 0.
  const chartData: SeverityCount[] = SEVERITY_ORDER.map((severity) => {
    const found = data.find(
      (d) => d.severity.toUpperCase() === severity,
    );
    return { severity, count: found?.count ?? 0 };
  });

  return (
    <div className="flex h-full flex-col gap-2">
      <h3 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
        Incidents by Severity
      </h3>

      <ResponsiveContainer width="100%" height={200}>
        <BarChart
          data={chartData}
          margin={{ top: 4, right: 8, left: -16, bottom: 0 }}
          barCategoryGap="30%"
        >
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="rgba(255,255,255,0.05)"
            vertical={false}
          />
          <XAxis
            dataKey="severity"
            tickFormatter={(v: string) => SEVERITY_LABEL[v] ?? v}
            tick={{ fill: '#7a8499', fontSize: 11, fontWeight: 600 }}
            axisLine={{ stroke: 'rgba(255,255,255,0.08)' }}
            tickLine={false}
          />
          <YAxis
            allowDecimals={false}
            tick={{ fill: '#7a8499', fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            content={<CustomTooltip />}
            cursor={{ fill: 'rgba(255,255,255,0.03)' }}
          />
          <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={48}>
            {chartData.map((entry) => (
              <Cell
                key={entry.severity}
                fill={getSeverityColor(entry.severity)}
                fillOpacity={entry.count === 0 ? 0.25 : 0.85}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
