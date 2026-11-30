/**
 * ActiveIncidentsPage
 *
 * Shows all unresolved incidents (ACTIVE, INVESTIGATING, ESCALATED) with:
 *  - Live 15-second auto-refresh
 *  - WebSocket invalidation on incident_created / incident_updated
 *  - Animated "LIVE" badge in the header
 *  - Export CSV action
 *  - Pagination controls
 */

import { useState, useCallback, useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Download, ChevronLeft, ChevronRight, RefreshCw } from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';
import { IncidentFilters, IncidentTable } from '../components/incidents';
import type { IncidentFilters as IncidentFiltersState } from '../components/incidents';

import { incidentsApi } from '../services/incidentsApi';
import { reportsApi } from '../services/reportsApi';
import { useWebSocket } from '../contexts/WebSocketContext';

// ── Constants ─────────────────────────────────────────────────────────────────

const PAGE_SIZE = 20;
const REFETCH_INTERVAL_MS = 15_000;

/** Pre-filter: only show unresolved incidents */
const ACTIVE_STATUSES = ['ACTIVE', 'INVESTIGATING', 'ESCALATED'];

// ── Helpers ───────────────────────────────────────────────────────────────────

function buildQueryParams(
  filters: IncidentFiltersState,
  page: number,
): Record<string, unknown> {
  const params: Record<string, unknown> = {
    page,
    page_size: PAGE_SIZE,
  };

  // Status: union of the page-level pre-filter and any user-selected statuses.
  // If the user hasn't picked statuses, default to the active set.
  const userStatuses = filters.status.length > 0 ? filters.status : ACTIVE_STATUSES;
  // Intersect with the ACTIVE_STATUSES so the page never shows resolved items.
  const effectiveStatuses = userStatuses.filter((s) => ACTIVE_STATUSES.includes(s));
  if (effectiveStatuses.length > 0) {
    params.verification_status = effectiveStatuses.join(',');
  }

  if (filters.severity.length > 0) params.severity = filters.severity.join(',');
  if (filters.category.length > 0) params.category = filters.category.join(',');
  if (filters.cameraId.length > 0) params.camera_id = filters.cameraId.join(',');
  if (filters.search) params.search = filters.search;
  if (filters.dateFrom) params.date_from = filters.dateFrom;
  if (filters.dateTo) params.date_to = filters.dateTo;

  return params;
}

function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ── Live badge ────────────────────────────────────────────────────────────────

function LiveBadge() {
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider border border-accent-red/50 bg-accent-red/10 text-accent-red"
      aria-label="Live feed"
    >
      {/* Pulsing dot */}
      <span className="relative flex h-2 w-2">
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-accent-red opacity-75" />
        <span className="relative inline-flex rounded-full h-2 w-2 bg-accent-red" />
      </span>
      LIVE
    </span>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function ActiveIncidentsPage() {
  const queryClient = useQueryClient();
  const { subscribe } = useWebSocket();

  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<IncidentFiltersState>({
    severity: [],
    category: [],
    status: ACTIVE_STATUSES,
    verificationStatus: [],
    cameraId: [],
    search: '',
    dateFrom: '',
    dateTo: '',
  });
  const [exportLoading, setExportLoading] = useState(false);

  const queryParams = buildQueryParams(filters, page);

  // ── Data fetch ────────────────────────────────────────────────────────────

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['incidents', 'active', queryParams],
    queryFn: () => incidentsApi.list(queryParams),
    refetchInterval: REFETCH_INTERVAL_MS,
    staleTime: 10_000,
  });

  const incidents = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // ── WebSocket invalidation ────────────────────────────────────────────────

  useEffect(() => {
    const invalidate = () => {
      queryClient.invalidateQueries({ queryKey: ['incidents', 'active'] });
    };

    const unsubCreate = subscribe('incident_created', invalidate);
    const unsubUpdate = subscribe('incident_updated', invalidate);

    return () => {
      unsubCreate();
      unsubUpdate();
    };
  }, [subscribe, queryClient]);

  // ── Handlers ──────────────────────────────────────────────────────────────

  const handleFiltersChange = useCallback((next: IncidentFiltersState) => {
    setFilters(next);
    setPage(1);
  }, []);

  const handleExportCSV = useCallback(async () => {
    setExportLoading(true);
    try {
      const blob = await reportsApi.downloadIncidentReport({
        ...queryParams,
        format: 'csv',
      });
      triggerDownload(blob, `active-incidents-${new Date().toISOString().slice(0, 10)}.csv`);
    } catch {
      // Silently fail — the user can retry
    } finally {
      setExportLoading(false);
    }
  }, [queryParams]);

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-bold text-text-primary">Active Incidents</h1>
            <LiveBadge />
            {!isLoading && (
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-accent-green/10 text-accent-green border border-accent-green/30">
                {total} active
              </span>
            )}
          </div>
          <p className="text-text-secondary text-sm">
            Real-time monitoring of active security incidents
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => refetch()}
            disabled={isLoading}
            aria-label="Refresh incidents"
          >
            <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} />
            Refresh
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={handleExportCSV}
            loading={exportLoading}
            disabled={exportLoading || total === 0}
          >
            <Download size={14} />
            Export CSV
          </Button>
        </div>
      </div>

      {/* Filters */}
      <IncidentFilters onFiltersChange={handleFiltersChange} />

      {/* Loading skeleton */}
      {isLoading && (
        <div className="flex flex-col gap-3">
          {Array.from({ length: 8 }).map((_, i) => (
            <div
              key={i}
              className="h-12 rounded-lg bg-bg-secondary border border-border animate-pulse"
            />
          ))}
        </div>
      )}

      {/* Error state */}
      {isError && !isLoading && (
        <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-6 flex flex-col items-center gap-3 text-accent-red">
          <AlertTriangle size={24} className="shrink-0" />
          <p className="text-sm font-medium">Failed to load active incidents.</p>
          <Button variant="danger" size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      )}

      {/* Table */}
      {!isLoading && !isError && (
        <>
          <IncidentTable incidents={incidents} isLoading={false} />

          {/* Pagination */}
          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between gap-3 pt-2">
              <span className="text-xs text-text-muted">
                Showing {(page - 1) * PAGE_SIZE + 1}–
                {Math.min(page * PAGE_SIZE, total)} of {total} incidents
              </span>
              <div className="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                  aria-label="Previous page"
                >
                  <ChevronLeft size={14} />
                  Prev
                </Button>
                <Badge className="bg-bg-tertiary text-text-secondary border-border px-3 py-1">
                  {page} / {totalPages}
                </Badge>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  aria-label="Next page"
                >
                  Next
                  <ChevronRight size={14} />
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
