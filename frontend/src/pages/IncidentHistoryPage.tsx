/**
 * IncidentHistoryPage
 *
 * Shows the complete historical record of all incidents (all statuses,
 * including resolved), defaulting to the last 30 days. Supports:
 *  - Full filter set via IncidentFilters (backed by URL params)
 *  - Export CSV and Export PDF actions
 *  - Pagination controls
 */

import { useState, useCallback } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, Download, ChevronLeft, ChevronRight, FileText } from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';
import { IncidentFilters, IncidentTable } from '../components/incidents';
import type { IncidentFilters as IncidentFiltersState } from '../components/incidents';

import { incidentsApi } from '../services/incidentsApi';
import { reportsApi } from '../services/reportsApi';

// ── Constants ─────────────────────────────────────────────────────────────────

const PAGE_SIZE = 25;

/** Default "from" date: 30 days ago in YYYY-MM-DD format */
function thirtyDaysAgo(): string {
  const d = new Date();
  d.setDate(d.getDate() - 30);
  return d.toISOString().slice(0, 10);
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function buildQueryParams(
  filters: IncidentFiltersState,
  page: number,
): Record<string, unknown> {
  const params: Record<string, unknown> = {
    page,
    page_size: PAGE_SIZE,
  };

  // No status pre-filter — history shows all incidents.
  if (filters.status.length > 0) params.verification_status = filters.status.join(',');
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

// ── Main Page ─────────────────────────────────────────────────────────────────

export function IncidentHistoryPage() {
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<IncidentFiltersState>({
    severity: [],
    category: [],
    status: [],
    verificationStatus: [],
    cameraId: [],
    search: '',
    dateFrom: thirtyDaysAgo(),
    dateTo: '',
  });
  const [csvLoading, setCsvLoading] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);

  const queryParams = buildQueryParams(filters, page);

  // ── Data fetch ────────────────────────────────────────────────────────────

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['incidents', 'history', queryParams],
    queryFn: () => incidentsApi.list(queryParams),
    staleTime: 30_000,
  });

  const incidents = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // ── Handlers ──────────────────────────────────────────────────────────────

  const handleFiltersChange = useCallback((next: IncidentFiltersState) => {
    setFilters(next);
    setPage(1);
  }, []);

  const handleExportCSV = useCallback(async () => {
    setCsvLoading(true);
    try {
      const blob = await reportsApi.downloadIncidentReport({
        ...queryParams,
        format: 'csv',
      });
      triggerDownload(blob, `incident-history-${new Date().toISOString().slice(0, 10)}.csv`);
    } catch {
      // Silently fail — user can retry
    } finally {
      setCsvLoading(false);
    }
  }, [queryParams]);

  const handleExportPDF = useCallback(async () => {
    setPdfLoading(true);
    try {
      const blob = await reportsApi.downloadIncidentReport({
        ...queryParams,
        format: 'pdf',
      });
      triggerDownload(blob, `incident-history-${new Date().toISOString().slice(0, 10)}.pdf`);
    } catch {
      // Silently fail — user can retry
    } finally {
      setPdfLoading(false);
    }
  }, [queryParams]);

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-bold text-text-primary">Incident History</h1>
            {!isLoading && (
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-bg-tertiary text-text-secondary border border-border">
                {total.toLocaleString()} total
              </span>
            )}
          </div>
          <p className="text-text-secondary text-sm">
            Complete historical record of all security incidents
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="secondary"
            size="sm"
            onClick={handleExportCSV}
            loading={csvLoading}
            disabled={csvLoading || total === 0}
          >
            <Download size={14} />
            Export CSV
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={handleExportPDF}
            loading={pdfLoading}
            disabled={pdfLoading || total === 0}
          >
            <FileText size={14} />
            Export PDF
          </Button>
        </div>
      </div>

      {/* Filters */}
      <IncidentFilters onFiltersChange={handleFiltersChange} />

      {/* Loading skeleton */}
      {isLoading && (
        <div className="flex flex-col gap-3">
          {Array.from({ length: 10 }).map((_, i) => (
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
          <p className="text-sm font-medium">Failed to load incident history.</p>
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
                {Math.min(page * PAGE_SIZE, total)} of {total.toLocaleString()} incidents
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
