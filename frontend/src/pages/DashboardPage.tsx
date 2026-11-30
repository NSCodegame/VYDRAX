/**
 * DashboardPage — Command Centre
 *
 * Assembles all dashboard components, fetches live data via TanStack Query,
 * and subscribes to WebSocket events for real-time updates.
 *
 * Layout:
 *   - Header: title, last-updated timestamp, Refresh button, demo notice
 *   - Row 1: StatsGrid (full width)
 *   - Row 2: ThreatChart (60%) + CategoryChart (40%)
 *   - Row 3: EventTimeline (50%) + CameraStatusPanel (50%)
 *
 * Not included: Sidebar / Topbar — those live in AppLayout.
 */

import { useCallback } from 'react';
import { useQuery } from '@tanstack/react-query';
import { RefreshCw, AlertCircle, Info } from 'lucide-react';

import { Button } from '../components/ui';
import {
  StatsGrid,
  ThreatChart,
  CategoryChart,
  EventTimeline,
  CameraStatusPanel,
} from '../components/dashboard';

import { dashboardApi } from '../services/dashboardApi';
import { camerasApi } from '../services/camerasApi';
import { useWebSocket } from '../contexts/WebSocketContext';

import type { DashboardOverview, AnalyticsData } from '../types';

// ── Default / fallback data ───────────────────────────────────────────────────

const EMPTY_OVERVIEW: DashboardOverview = {
  total_cameras: 0,
  connected_cameras: 0,
  offline_cameras: 0,
  active_incidents: 0,
  critical_incidents: 0,
  pending_verification: 0,
  resolved_incidents: 0,
};

const EMPTY_ANALYTICS: AnalyticsData = {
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

function formatLastUpdated(date: Date | null): string {
  if (!date) return '—';
  return date.toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

// ── Component ─────────────────────────────────────────────────────────────────

export function DashboardPage() {
  const { isConnected } = useWebSocket();

  // ── Data queries ────────────────────────────────────────────────────────────

  const {
    data: overview,
    isLoading: overviewLoading,
    isError: overviewError,
    dataUpdatedAt: overviewUpdatedAt,
    refetch: refetchOverview,
  } = useQuery({
    queryKey: ['dashboard', 'overview'],
    queryFn: () => dashboardApi.getOverview(),
    refetchInterval: 30_000,
    staleTime: 15_000,
  });

  const {
    data: analytics,
    isLoading: analyticsLoading,
    isError: analyticsError,
    refetch: refetchAnalytics,
  } = useQuery({
    queryKey: ['dashboard', 'analytics'],
    queryFn: () => dashboardApi.getAnalytics(),
    refetchInterval: 30_000,
    staleTime: 15_000,
  });

  const {
    data: cameraList,
    isLoading: camerasLoading,
    isError: camerasError,
    refetch: refetchCameras,
  } = useQuery({
    queryKey: ['cameras', 'list'],
    queryFn: () => camerasApi.list(),
    refetchInterval: 30_000,
    staleTime: 15_000,
  });

  // ── Derived state ───────────────────────────────────────────────────────────

  const hasError = overviewError || analyticsError || camerasError;

  const cameras = cameraList?.cameras ?? [];

  const lastUpdated =
    overviewUpdatedAt > 0 ? new Date(overviewUpdatedAt) : null;

  // Demo mode: check if any incident from analytics is tagged is_demo,
  // or if the overview itself carries an is_demo flag (backend may add this).
  const isDemoMode =
    (overview as (DashboardOverview & { is_demo?: boolean }) | undefined)
      ?.is_demo === true;

  // ── Refresh handler ─────────────────────────────────────────────────────────

  const handleRefresh = useCallback(() => {
    void refetchOverview();
    void refetchAnalytics();
    void refetchCameras();
  }, [refetchOverview, refetchAnalytics, refetchCameras]);

  const isRefreshing = overviewLoading || analyticsLoading || camerasLoading;

  // ── Render ──────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-6">
      {/* ── Page Header ──────────────────────────────────────────────────── */}
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">
            Command Centre
          </h1>
          <p className="mt-0.5 text-sm text-text-secondary">
            Live operational overview
            {lastUpdated && (
              <span className="ml-2 text-text-tertiary">
                · Last updated {formatLastUpdated(lastUpdated)}
              </span>
            )}
          </p>
        </div>

        <div className="flex items-center gap-3 mt-3 sm:mt-0">
          {/* WebSocket connection indicator */}
          <span className="flex items-center gap-1.5">
            <span
              className={[
                'inline-block h-2 w-2 rounded-full',
                isConnected
                  ? 'bg-accent-green animate-pulse'
                  : 'bg-accent-red',
              ].join(' ')}
            />
            <span className="text-xs text-text-secondary">
              {isConnected ? 'Live' : 'Disconnected'}
            </span>
          </span>

          <Button
            variant="secondary"
            size="sm"
            loading={isRefreshing}
            onClick={handleRefresh}
            aria-label="Refresh dashboard data"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </Button>
        </div>
      </div>

      {/* ── Demo mode notice ──────────────────────────────────────────────── */}
      {isDemoMode && (
        <div className="flex items-start gap-3 rounded-lg border border-accent-cyan/30 bg-accent-cyan/5 px-4 py-3">
          <Info className="mt-0.5 h-4 w-4 flex-shrink-0 text-accent-cyan" aria-hidden="true" />
          <p className="text-sm text-accent-cyan">
            <span className="font-semibold">Demo mode active.</span>{' '}
            The data shown is simulated for demonstration purposes.
          </p>
        </div>
      )}

      {/* ── Error banner ──────────────────────────────────────────────────── */}
      {hasError && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border border-accent-red/30 bg-accent-red/5 px-4 py-3"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0 text-accent-red" aria-hidden="true" />
          <div className="text-sm">
            <p className="font-semibold text-accent-red">
              Failed to load dashboard data
            </p>
            <p className="mt-0.5 text-text-secondary">
              One or more data sources could not be reached. Data shown may be
              stale.{' '}
              <button
                onClick={handleRefresh}
                className="underline text-accent-cyan hover:text-accent-cyan/80 focus:outline-none"
              >
                Retry
              </button>
            </p>
          </div>
        </div>
      )}

      {/* ── Row 1: Stats (full width) ─────────────────────────────────────── */}
      <section aria-label="Key metrics">
        <StatsGrid
          data={overview ?? EMPTY_OVERVIEW}
          loading={overviewLoading}
        />
      </section>

      {/* ── Row 2: ThreatChart (60%) + CategoryChart (40%) ───────────────── */}
      <section
        aria-label="Incident analytics"
        className="grid grid-cols-1 gap-4 lg:grid-cols-5"
      >
        <div className="rounded-xl border border-border bg-bg-secondary p-5 lg:col-span-3">
          <ThreatChart
            data={analytics?.incidents_by_severity ?? EMPTY_ANALYTICS.incidents_by_severity}
            loading={analyticsLoading}
          />
        </div>

        <div className="rounded-xl border border-border bg-bg-secondary p-5 lg:col-span-2">
          <CategoryChart
            data={analytics?.incidents_by_category ?? EMPTY_ANALYTICS.incidents_by_category}
            loading={analyticsLoading}
          />
        </div>
      </section>

      {/* ── Row 3: EventTimeline (50%) + CameraStatusPanel (50%) ─────────── */}
      <section
        aria-label="Live feed and camera status"
        className="grid grid-cols-1 gap-4 lg:grid-cols-2"
      >
        <div className="rounded-xl border border-border bg-bg-secondary p-5">
          <EventTimeline />
        </div>

        <div className="rounded-xl border border-border bg-bg-secondary p-5">
          <CameraStatusPanel cameras={cameras} loading={camerasLoading} />
        </div>
      </section>
    </div>
  );
}
