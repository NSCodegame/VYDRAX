/**
 * CategoryChart — Incident category pie chart.
 *
 * Uses Recharts PieChart with a custom legend and dark-navy tooltip.
 * Category names are truncated for the legend to keep the layout tidy.
 */

import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import type { TooltipProps } from 'recharts';
import { Skeleton } from '../ui';
import type { CategoryCount } from '../../types';

// ── Types ─────────────────────────────────────────────────────────────────────

interface Props {
  data: CategoryCount[];
  loading: boolean;
}

// ── Colour palette ────────────────────────────────────────────────────────────

// A set of visually distinct colours compatible with the dark navy background.
const PALETTE = [
  '#00ff9d', // accent-green
  '#00d4ff', // accent-cyan
  '#ffb300', // accent-amber
  '#ff3b3b', // accent-red
  '#ff6b35', // orange
  '#6b7cff', // indigo
  '#c084fc', // purple
  '#34d399', // emerald
  '#f472b6', // pink
  '#38bdf8', // sky
  '#a3e635', // lime
];

function getColor(index: number): string {
  return PALETTE[index % PALETTE.length];
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatCategory(raw: string): string {
  return raw
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

// ── Custom tooltip ────────────────────────────────────────────────────────────

function CustomTooltip({ active, payload }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null;
  const { category, count } = payload[0].payload as CategoryCount;
  const color = payload[0].payload.fill as string;

  return (
    <div className="rounded-lg border border-border bg-bg-primary px-4 py-3 shadow-xl">
      <p className="text-xs font-semibold" style={{ color }}>
        {formatCategory(category)}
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

// ── Custom legend ─────────────────────────────────────────────────────────────

interface LegendPayloadItem {
  value: string;
  color: string;
  payload?: { count: number };
}

function CustomLegend({ payload }: { payload?: LegendPayloadItem[] }) {
  if (!payload?.length) return null;

  return (
    <ul className="mt-2 flex flex-wrap justify-center gap-x-4 gap-y-1.5">
      {payload.map((entry) => (
        <li key={entry.value} className="flex items-center gap-1.5">
          <span
            className="inline-block h-2.5 w-2.5 rounded-full flex-shrink-0"
            style={{ backgroundColor: entry.color }}
          />
          <span className="text-xs text-text-secondary">
            {formatCategory(entry.value)}
          </span>
          {entry.payload?.count !== undefined && (
            <span className="text-xs font-semibold text-text-primary tabular-nums">
              ({entry.payload.count})
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export function CategoryChart({ data, loading }: Props) {
  if (loading) {
    return (
      <div className="flex flex-col gap-3">
        <Skeleton className="h-6 w-44" />
        <Skeleton className="mx-auto h-40 w-40 rounded-full" />
        <Skeleton className="h-12 w-full" />
      </div>
    );
  }

  if (!data.length) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 py-8">
        <p className="text-sm text-text-secondary">No category data available</p>
      </div>
    );
  }

  // Attach fill colour to each datum so tooltip/legend can reference it.
  const chartData = data.map((d, i) => ({ ...d, fill: getColor(i) }));

  return (
    <div className="flex h-full flex-col gap-2">
      <h3 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
        Incidents by Category
      </h3>

      <ResponsiveContainer width="100%" height={220}>
        <PieChart>
          <Pie
            data={chartData}
            dataKey="count"
            nameKey="category"
            cx="50%"
            cy="45%"
            innerRadius="40%"
            outerRadius="68%"
            paddingAngle={2}
            strokeWidth={0}
          >
            {chartData.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={entry.fill} fillOpacity={0.85} />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip />} />
          <Legend
            content={
              <CustomLegend
                payload={chartData.map((d) => ({
                  value: d.category,
                  color: d.fill,
                  payload: { count: d.count },
                }))}
              />
            }
          />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
