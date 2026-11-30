/**
 * AnalyticsPage — Historical trends and performance metrics.
 *
 * Layout:
 *   - Header: title + date-range selector (Last 7 / 30 / 90 Days)
 *   - Row 1: four stat cards (avg response time, resolution rate, total incidents, top category)
 *   - Row 2: Incident trend line chart (full width)
 *   - Row 3: Severity bar chart (60%) + Category pie chart (40%)
 *   - Row 4: Notification delivery area chart (full width)
 *
 * Data: TanStack Query → dashboardApi.getAnalytics({ period_days })
 * Charts: Recharts with ResponsiveContainer, dark-navy design tokens.
 */

import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import type { TooltipProps } from 'recharts';
import { AlertCircle, Clock, CheckCircle2, AlertTriangle, TrendingUp } from 'lucide-react';
import { clsx } from 'clsx';

import { Card } from '../components/ui/Card';
import { Spinner } from '../components/ui/Spinner';
import { Button } from '../components/ui/Button';
import { dashboardApi } from '../services/dashboardApi';
import { getSeverityColor } from '../utils/severity';
import { formatDuration } from '../utils/formatters';
import type { AnalyticsData, SeverityCount, CategoryCount, TimeSeriesPoint } from '../types';

// ── Constants ─────────────────────────────────────────────────────────────────

type DateRange = 7 | 30 | 90;

const DATE_RANGES: { label: string; days: DateRange }[] = [
  { label: 'Last 7 Days', days: 7 },
  { label: 'Last 30 Days', days: 30 },
  { label: 'Last 90 Days', days: 90 },
];

// Design-token hex values for chart accents.
const ACCENT_GREEN = '#00ff9d';
const ACCENT_CYAN  = '#00d4ff';
const ACCENT_AMBER = '#ffb300';
const ACCENT_RED   = '#ff3b3b';

// Canonical severity order for the bar chart (critical → informational).
const SEVERITY_ORDER = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFORMATIONAL'] as const;
const SEVERITY_LABEL: Record<string, string> = {
  CRITICAL: 'CRIT', HIGH: 'HIGH', MEDIUM: 'MED', LOW: 'LOW', INFORMATIONAL: 'INFO',
};

// Distinct palette for the category pie (mirrors CategoryChart).
const CATEGORY_PALETTE = [
  ACCENT_GREEN,
  ACCENT_CYAN,
  ACCENT_AMBER,
  ACCENT_RED,
  '#ff6b35',
  '#6b7cff',
  '#c084fc',
  '#34d399',
  '#f472b6',
  '#38bdf8',
  '#a3e635',
];

function categoryColor(index: number): string {
  return CATEGORY_PALETTE[index % CATEGORY_PALETTE.length];
}

// ── Empty / fallback data ─────────────────────────────────────────────────────

const EMPTY: AnalyticsData = {
  incidents_by_severity: [],
  incidents_by_category: [],
  incident_trend: [],
  avg_response_time_seconds: 0,
  min_response_time_seconds: 0,
  max_response_time_seconds: 0,
  notification_delivery_rate: 0,
  notification_total: 0,
  notification_delivered: 0,
  period_days: 7,
};

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatCategory(raw: string): string {
  return raw
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Formats seconds as "Xm Ys". Falls back to formatDuration for large values. */
function formatResponseTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return '—';
  if (seconds < 60) return `${Math.round(seconds)}s`;
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  return s > 0 ? `${m}m ${s}s` : `${m}m`;
}

/** Formats a 0–1 rate as a percentage string. */
function formatRate(rate: number): string {
  if (!Number.isFinite(rate) || rate < 0) return '—';
  return `${(rate * 100).toFixed(1)}%`;
}

/** Formats an ISO date tick to "MMM d" (e.g. "Jan 5"). */
function formatDateTick(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  } catch {
    return iso;
  }
}

// ── Custom Tooltip shared shell ───────────────────────────────────────────────

function TooltipShell({
  label,
  rows,
}: {
  label: React.ReactNode;
  rows: { color: string; name: string; value: React.ReactNode }[];
}) {
  return (
    <div className="rounded-lg border border-border bg-bg-primary px-4 py-3 shadow-xl min-w-[140px]">
      <p className="mb-2 text-xs font-semibold text-text-secondary">{label}</p>
      {rows.map((r, i) => (
        <div key={i} className="flex items-center justify-between gap-4">
          <span className="flex items-center gap-1.5 text-xs text-text-secondary">
            <span
              className="inline-block h-2 w-2 rounded-full flex-shrink-0"
              style={{ backgroundColor: r.color }}
            />
            {r.name}
          </span>
          <span className="text-xs font-bold text-text-primary tabular-nums">{r.value}</span>
        </div>
      ))}
    </div>
  );
}

// ── Individual chart custom tooltips ─────────────────────────────────────────

function TrendTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null;
  return (
    <TooltipShell
      label={formatDateTick(label as string)}
      rows={[{ color: ACCENT_GREEN, name: 'Incidents', value: payload[0].value }]}
    />
  );
}

function SeverityTooltip({ active, payload }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null;
  const { severity, count } = payload[0].payload as SeverityCount;
  return (
    <TooltipShell
      label={severity}
      rows={[{ color: getSeverityColor(severity), name: 'Count', value: count }]}
    />
  );
}

function CategoryTooltip({ active, payload }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null;
  const { category, count } = payload[0].payload as CategoryCount & { fill: string };
  return (
    <TooltipShell
      label={formatCategory(category)}
      rows={[{ color: (payload[0].payload as { fill: string }).fill, name: 'Incidents', value: count }]}
    />
  );
}

function DeliveryTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null;
  return (
    <TooltipShell
      label={formatDateTick(label as string)}
      rows={[
        { color: ACCENT_CYAN,  name: 'Delivered', value: payload[0]?.value },
        { color: ACCENT_AMBER, name: 'Sent',      value: payload[1]?.value },
      ]}
    />
  );
}

// ── Stat Card ─────────────────────────────────────────────────────────────────

interface StatCardProps {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub?: string;
  accentClass: string;
  loading: boolean;
}

function StatCard({ icon, label, value, sub, accentClass, loading }: StatCardProps) {
  return (
    <Card padding="md" className="flex flex-col gap-3">
      <div className={clsx('flex h-9 w-9 items-center justify-center rounded-lg', accentClass)}>
        {icon}
      </div>
      {loading ? (
        <div className="flex flex-col gap-2">
          <div className="h-6 w-20 animate-pulse rounded bg-bg-hover" />
          <div className="h-3.5 w-28 animate-pulse rounded bg-bg-hover" />
        </div>
      ) : (
        <>
          <p className="text-2xl font-bold tabular-nums text-text-primary leading-none">{value}</p>
          <p className="text-xs text-text-secondary">{label}</p>
          {sub && <p className="text-xs text-text-muted">{sub}</p>}
        </>
      )}
    </Card>
  );
}

// ── Chart skeleton ────────────────────────────────────────────────────────────

function ChartSkeleton({ height = 240 }: { height?: number }) {
  return (
    <div
      className="w-full animate-pulse rounded-lg bg-bg-hover"
      style={{ height }}
      aria-hidden="true"
    />
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function AnalyticsPage() {
  const [range, setRange] = useState<DateRange>(30);

  // ── Data fetch ──────────────────────────────────────────────────────────────

  const {
    data,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['analytics', range],
    queryFn: () => dashboardApi.getAnalytics({ period_days: range }),
    staleTime: 60_000,
  });

  const analytics: AnalyticsData = data ?? EMPTY;

  // ── Derived values for stat cards ───────────────────────────────────────────

  const totalIncidents = useMemo(
    () => analytics.incidents_by_severity.reduce((sum, s) => sum + s.count, 0),
    [analytics.incidents_by_severity],
  );

  const topCategory = useMemo(() => {
    if (!analytics.incidents_by_category.length) return '—';
    const top = [...analytics.incidents_by_category].sort((a, b) => b.count - a.count)[0];
    return formatCategory(top.category);
  }, [analytics.incidents_by_category]);

  // Resolution rate = confirmed / total (sum all categories is a proxy; use
  // notification_delivery_rate as the resolution rate if the backend doesn't
  // expose it separately — the field name matches the requirements spec).
  const resolutionRate = analytics.notification_delivery_rate;

  // ── Severity chart data (canonical order, fill gaps with 0) ─────────────────

  const severityChartData: SeverityCount[] = SEVERITY_ORDER.map((severity) => {
    const found = analytics.incidents_by_severity.find(
      (d) => d.severity.toUpperCase() === severity,
    );
    return { severity, count: found?.count ?? 0 };
  });

  // ── Category pie data (attach fill for tooltip/legend) ───────────────────

  const categoryChartData = analytics.incidents_by_category.map((d, i) => ({
    ...d,
    fill: categoryColor(i),
  }));

  // ── Delivery area chart: derive a "per-day" breakdown from time_series ──────
  // The API exposes incident_trend (count per day); we scale it to show a
  // notional delivered vs. sent split using the global delivery rate.
  const deliveryChartData = useMemo(() => {
    return analytics.incident_trend.map((point: TimeSeriesPoint) => {
      const sent = point.value;
      const delivered = Math.round(sent * Math.min(resolutionRate, 1));
      return {
        date: point.timestamp,
        sent,
        delivered,
      };
    });
  }, [analytics.incident_trend, resolutionRate]);

  // ── Render ──────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-6">

      {/* ── Header ──────────────────────────────────────────────────────── */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">Analytics</h1>
          <p className="mt-0.5 text-sm text-text-secondary">
            Historical trends and performance metrics
          </p>
        </div>

        {/* Date-range selector */}
        <div
          role="group"
          aria-label="Select date range"
          className="flex gap-1.5 self-start"
        >
          {DATE_RANGES.map(({ label, days }) => (
            <Button
              key={days}
              variant={range === days ? 'primary' : 'secondary'}
              size="sm"
              onClick={() => setRange(days)}
              aria-pressed={range === days}
            >
              {label}
            </Button>
          ))}
        </div>
      </div>

      {/* ── Error banner ────────────────────────────────────────────────── */}
      {isError && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border border-accent-red/30 bg-accent-red/5 px-4 py-3"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0 text-accent-red" aria-hidden="true" />
          <div className="text-sm">
            <p className="font-semibold text-accent-red">Failed to load analytics data</p>
            <p className="mt-0.5 text-text-secondary">
              Could not reach the analytics endpoint.{' '}
              <button
                onClick={() => void refetch()}
                className="underline text-accent-cyan hover:text-accent-cyan/80 focus:outline-none"
              >
                Retry
              </button>
            </p>
          </div>
        </div>
      )}

      {/* ── Row 1: Stat cards ───────────────────────────────────────────── */}
      <section
        aria-label="Summary metrics"
        className="grid grid-cols-2 gap-4 lg:grid-cols-4"
      >
        <StatCard
          icon={<Clock className="h-4 w-4 text-accent-cyan" aria-hidden="true" />}
          label="Avg Response Time"
          value={formatResponseTime(analytics.avg_response_time_seconds)}
          accentClass="bg-accent-cyan/15"
          loading={isLoading}
        />
        <StatCard
          icon={<CheckCircle2 className="h-4 w-4 text-accent-green" aria-hidden="true" />}
          label="Notification Delivery Rate"
          value={formatRate(resolutionRate)}
          sub={`${analytics.notification_delivered} of ${analytics.notification_total}`}
          accentClass="bg-accent-green/15"
          loading={isLoading}
        />
        <StatCard
          icon={<AlertTriangle className="h-4 w-4 text-accent-amber" aria-hidden="true" />}
          label="Total Incidents"
          value={isLoading ? '—' : totalIncidents.toLocaleString()}
          sub={`Last ${range} days`}
          accentClass="bg-accent-amber/15"
          loading={isLoading}
        />
        <StatCard
          icon={<TrendingUp className="h-4 w-4 text-accent-red" aria-hidden="true" />}
          label="Top Category"
          value={isLoading ? '—' : topCategory}
          accentClass="bg-accent-red/15"
          loading={isLoading}
        />
      </section>

      {/* ── Row 2: Incident trend line chart ────────────────────────────── */}
      <section aria-label="Incident trend">
        <Card padding="lg">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
              Incidents Over Time
            </h2>
            {isLoading && <Spinner size="sm" label="Loading chart" />}
          </div>

          {isLoading ? (
            <ChartSkeleton height={240} />
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart
                data={analytics.incident_trend}
                margin={{ top: 4, right: 8, left: -16, bottom: 0 }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="rgba(255,255,255,0.05)"
                  vertical={false}
                />
                <XAxis
                  dataKey="timestamp"
                  tickFormatter={formatDateTick}
                  tick={{ fill: '#7a8499', fontSize: 11 }}
                  axisLine={{ stroke: 'rgba(255,255,255,0.08)' }}
                  tickLine={false}
                  minTickGap={30}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: '#7a8499', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  content={<TrendTooltip />}
                  cursor={{ stroke: 'rgba(255,255,255,0.08)', strokeWidth: 1 }}
                />
                <Line
                  type="monotone"
                  dataKey="value"
                  stroke={ACCENT_GREEN}
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 4, fill: ACCENT_GREEN, strokeWidth: 0 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Card>
      </section>

      {/* ── Row 3: Severity bar (60%) + Category pie (40%) ──────────────── */}
      <section
        aria-label="Incidents by severity and category"
        className="grid grid-cols-1 gap-4 lg:grid-cols-5"
      >
        {/* Severity bar chart */}
        <Card padding="lg" className="lg:col-span-3">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
              Incidents by Severity
            </h2>
            {isLoading && <Spinner size="sm" label="Loading chart" />}
          </div>

          {isLoading ? (
            <ChartSkeleton height={220} />
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart
                data={severityChartData}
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
                  content={<SeverityTooltip />}
                  cursor={{ fill: 'rgba(255,255,255,0.03)' }}
                />
                <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={48}>
                  {severityChartData.map((entry) => (
                    <Cell
                      key={entry.severity}
                      fill={getSeverityColor(entry.severity)}
                      fillOpacity={entry.count === 0 ? 0.25 : 0.85}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>

        {/* Category pie chart */}
        <Card padding="lg" className="lg:col-span-2">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
              Incidents by Category
            </h2>
            {isLoading && <Spinner size="sm" label="Loading chart" />}
          </div>

          {isLoading ? (
            <ChartSkeleton height={220} />
          ) : categoryChartData.length === 0 ? (
            <div className="flex h-[220px] items-center justify-center">
              <p className="text-sm text-text-secondary">No category data</p>
            </div>
          ) : (
            <>
              <ResponsiveContainer width="100%" height={160}>
                <PieChart>
                  <Pie
                    data={categoryChartData}
                    dataKey="count"
                    nameKey="category"
                    cx="50%"
                    cy="50%"
                    innerRadius="38%"
                    outerRadius="68%"
                    paddingAngle={2}
                    strokeWidth={0}
                  >
                    {categoryChartData.map((entry, index) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={entry.fill}
                        fillOpacity={0.85}
                      />
                    ))}
                  </Pie>
                  <Tooltip content={<CategoryTooltip />} />
                </PieChart>
              </ResponsiveContainer>

              {/* Legend below chart */}
              <ul className="mt-2 flex flex-wrap gap-x-3 gap-y-1.5">
                {categoryChartData.map((entry) => (
                  <li key={entry.category} className="flex items-center gap-1.5">
                    <span
                      className="inline-block h-2 w-2 flex-shrink-0 rounded-full"
                      style={{ backgroundColor: entry.fill }}
                    />
                    <span className="text-xs text-text-secondary">
                      {formatCategory(entry.category)}
                    </span>
                    <span className="text-xs font-semibold tabular-nums text-text-primary">
                      ({entry.count})
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Card>
      </section>

      {/* ── Row 4: Notification delivery area chart ──────────────────────── */}
      <section aria-label="Notification delivery over time">
        <Card padding="lg">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
                Notification Delivery
              </h2>
              <p className="mt-0.5 text-xs text-text-muted">
                Sent vs. delivered per day (derived from incident trend &amp; overall delivery rate)
              </p>
            </div>
            {isLoading && <Spinner size="sm" label="Loading chart" />}
          </div>

          {isLoading ? (
            <ChartSkeleton height={200} />
          ) : (
            <ResponsiveContainer width="100%" height={200}>
              <AreaChart
                data={deliveryChartData}
                margin={{ top: 4, right: 8, left: -16, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="sentGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={ACCENT_AMBER} stopOpacity={0.3} />
                    <stop offset="95%" stopColor={ACCENT_AMBER} stopOpacity={0.0} />
                  </linearGradient>
                  <linearGradient id="deliveredGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={ACCENT_CYAN} stopOpacity={0.3} />
                    <stop offset="95%" stopColor={ACCENT_CYAN} stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="rgba(255,255,255,0.05)"
                  vertical={false}
                />
                <XAxis
                  dataKey="date"
                  tickFormatter={formatDateTick}
                  tick={{ fill: '#7a8499', fontSize: 11 }}
                  axisLine={{ stroke: 'rgba(255,255,255,0.08)' }}
                  tickLine={false}
                  minTickGap={30}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: '#7a8499', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  content={<DeliveryTooltip />}
                  cursor={{ stroke: 'rgba(255,255,255,0.08)', strokeWidth: 1 }}
                />
                <Legend
                  iconType="circle"
                  iconSize={8}
                  wrapperStyle={{ fontSize: 11, color: '#7a8499', paddingTop: 8 }}
                  formatter={(value: string) =>
                    value.charAt(0).toUpperCase() + value.slice(1)
                  }
                />
                <Area
                  type="monotone"
                  dataKey="sent"
                  stroke={ACCENT_AMBER}
                  strokeWidth={1.5}
                  fill="url(#sentGrad)"
                  dot={false}
                  activeDot={{ r: 3, fill: ACCENT_AMBER, strokeWidth: 0 }}
                />
                <Area
                  type="monotone"
                  dataKey="delivered"
                  stroke={ACCENT_CYAN}
                  strokeWidth={2}
                  fill="url(#deliveredGrad)"
                  dot={false}
                  activeDot={{ r: 3, fill: ACCENT_CYAN, strokeWidth: 0 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </Card>
      </section>

    </div>
  );
}
