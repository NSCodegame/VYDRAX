/**
 * AuditLogsPage
 *
 * Read-only, paginated view of the platform audit trail.
 *
 * Access gate  — Super Administrator or Security Administrator only.
 * Columns      — timestamp, user (id), action badge, resource_type,
 *                resource_id, ip_address, details (truncated / expandable).
 * Filters      — date-from, date-to, user search, action, resource_type.
 *                All server-side except date range, which is applied
 *                client-side (the backend does not expose date filters).
 * Pagination   — prev/next with page counter; 25 rows per page.
 * Detail view  — clicking a row opens an inline expansion (or modal on
 *                narrow viewports) showing pretty-printed details JSON.
 */

import { useState, useCallback, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  ShieldAlert,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  X,
  Search,
  Filter,
  ClipboardList,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { clsx } from 'clsx';

import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Select } from '../components/ui/Select';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { Skeleton } from '../components/ui/Skeleton';
import { Card } from '../components/ui/Card';

import { adminApi } from '../services/adminApi';
import { useAuth } from '../contexts/AuthContext';
import { formatTimestamp, truncateText } from '../utils/formatters';

import type { AuditLog } from '../types';

// ── Constants ─────────────────────────────────────────────────────────────────

const PAGE_SIZE = 25;

const ALLOWED_ROLES = ['Super Administrator', 'Security Administrator'];

/** Well-known action values for the filter dropdown. */
const ACTION_OPTIONS = [
  'LOGIN',
  'LOGOUT',
  'CREATE',
  'UPDATE',
  'DELETE',
  'DEACTIVATE',
  'VIEW',
  'EXPORT',
  'PASSWORD_RESET',
  'VERIFY',
  'ASSIGN',
  'RESOLVE',
  'ESCALATE',
  'DISPATCH',
] as const;

/** Well-known resource types for the filter dropdown. */
const RESOURCE_TYPE_OPTIONS = [
  'user',
  'camera',
  'incident',
  'video',
  'notification',
  'emergency_contact',
  'location',
  'system_setting',
  'report',
  'chatbot',
  'zone',
] as const;

// ── Action badge colours ───────────────────────────────────────────────────────

const ACTION_CLASSES: Record<string, string> = {
  CREATE:         'bg-accent-green/15 text-accent-green border-accent-green/30',
  UPDATE:         'bg-accent-cyan/15 text-accent-cyan border-accent-cyan/30',
  DELETE:         'bg-accent-red/15 text-accent-red border-accent-red/30',
  DEACTIVATE:     'bg-accent-amber/15 text-accent-amber border-accent-amber/30',
  LOGIN:          'bg-[rgba(107,124,255,0.15)] text-[#6b7cff] border-[rgba(107,124,255,0.3)]',
  LOGOUT:         'bg-bg-tertiary text-text-secondary border-border',
  PASSWORD_RESET: 'bg-accent-amber/15 text-accent-amber border-accent-amber/30',
  VERIFY:         'bg-accent-green/15 text-accent-green border-accent-green/30',
  ASSIGN:         'bg-accent-cyan/15 text-accent-cyan border-accent-cyan/30',
  RESOLVE:        'bg-accent-green/15 text-accent-green border-accent-green/30',
  ESCALATE:       'bg-accent-red/15 text-accent-red border-accent-red/30',
  DISPATCH:       'bg-accent-amber/15 text-accent-amber border-accent-amber/30',
  VIEW:           'bg-bg-tertiary text-text-secondary border-border',
  EXPORT:         'bg-bg-tertiary text-text-secondary border-border',
};

function ActionBadge({ action }: { action: string }) {
  const cls = ACTION_CLASSES[action.toUpperCase()] ?? 'bg-bg-tertiary text-text-secondary border-border';
  return (
    <span
      className={clsx(
        'inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold uppercase tracking-wider border',
        cls,
      )}
    >
      {action}
    </span>
  );
}

// ── Filter state ──────────────────────────────────────────────────────────────

interface Filters {
  dateFrom: string;
  dateTo: string;
  userSearch: string;
  action: string;
  resourceType: string;
}

function emptyFilters(): Filters {
  return { dateFrom: '', dateTo: '', userSearch: '', action: '', resourceType: '' };
}

// ── Detail modal ──────────────────────────────────────────────────────────────

interface DetailModalProps {
  log: AuditLog | null;
  onClose: () => void;
}

function DetailModal({ log, onClose }: DetailModalProps) {
  if (!log) return null;

  const detailsJson =
    log.details != null
      ? JSON.stringify(log.details, null, 2)
      : null;

  return (
    <Modal
      open={!!log}
      onClose={onClose}
      title="Audit Log Detail"
      description={`Entry ${log.id}`}
      size="lg"
      footer={
        <Button variant="ghost" size="sm" onClick={onClose}>
          Close
        </Button>
      }
    >
      <div className="space-y-4 text-sm">
        {/* Top metadata grid */}
        <div className="grid grid-cols-2 gap-x-6 gap-y-3">
          <MetaRow label="Timestamp" value={formatTimestamp(log.created_at, 'full')} />
          <MetaRow label="User ID" value={log.user_email ?? '—'} />
          <MetaRow label="Action" value={<ActionBadge action={log.action} />} />
          <MetaRow label="Resource Type" value={log.resource_type ?? '—'} />
          <MetaRow label="Resource ID" value={log.resource_id ?? '—'} />
          <MetaRow label="IP Address" value={log.ip_address ?? '—'} />
        </div>

        {/* Details JSON */}
        {detailsJson ? (
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-text-muted mb-2">
              Details
            </p>
            <pre
              className={clsx(
                'rounded-lg border border-border bg-bg-primary',
                'p-4 text-xs text-text-primary font-mono leading-relaxed',
                'overflow-auto max-h-72 scrollbar-vydrax',
              )}
            >
              {detailsJson}
            </pre>
          </div>
        ) : (
          <p className="text-xs text-text-muted italic">No additional details recorded.</p>
        )}
      </div>
    </Modal>
  );
}

function MetaRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-xs text-text-muted uppercase tracking-widest mb-0.5">{label}</p>
      <div className="text-sm text-text-primary font-medium break-all">
        {value}
      </div>
    </div>
  );
}

// ── Inline expansion row ──────────────────────────────────────────────────────

function ExpandedRow({
  log,
  colSpan,
}: {
  log: AuditLog;
  colSpan: number;
}) {
  const detailsJson =
    log.details != null ? JSON.stringify(log.details, null, 2) : null;

  return (
    <tr>
      <td
        colSpan={colSpan}
        className="px-4 py-4 bg-bg-primary border-b border-border/60"
      >
        <div className="space-y-3 text-sm max-w-4xl">
          <div className="grid grid-cols-3 gap-x-6 gap-y-2">
            <MetaRow label="User ID" value={log.user_email ?? '—'} />
            <MetaRow label="IP Address" value={log.ip_address ?? '—'} />
            <MetaRow label="Resource ID" value={log.resource_id ?? '—'} />
          </div>
          {detailsJson ? (
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-text-muted mb-1.5">
                Details JSON
              </p>
              <pre
                className={clsx(
                  'rounded-lg border border-border bg-bg-secondary',
                  'p-3 text-xs text-text-primary font-mono leading-relaxed',
                  'overflow-auto max-h-48 scrollbar-vydrax',
                )}
              >
                {detailsJson}
              </pre>
            </div>
          ) : (
            <p className="text-xs text-text-muted italic">No details recorded.</p>
          )}
        </div>
      </td>
    </tr>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function AuditLogsPage() {
  const { user: currentUser } = useAuth();

  const roleName = currentUser?.role?.name ?? '';
  const hasAccess = ALLOWED_ROLES.includes(roleName);

  // ── Filter state ───────────────────────────────────────────────────────────
  const [filters, setFilters] = useState<Filters>(emptyFilters());
  // "pending" filters are what the user is typing; we apply on explicit submit
  // or on each change (since we have a "Clear" that fires immediately)
  const [appliedFilters, setAppliedFilters] = useState<Filters>(emptyFilters());

  // ── Pagination ─────────────────────────────────────────────────────────────
  const [page, setPage] = useState(1);

  // ── Expanded row (inline) and modal ───────────────────────────────────────
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [modalLog, setModalLog] = useState<AuditLog | null>(null);

  // ── Build server query params ──────────────────────────────────────────────
  const queryParams = useMemo(() => {
    const p: Record<string, unknown> = {
      page,
      page_size: PAGE_SIZE,
    };
    if (appliedFilters.action) p.action = appliedFilters.action;
    if (appliedFilters.resourceType) p.resource_type = appliedFilters.resourceType;
    // user_id search: if user typed something, pass as user_id
    // (backend filters by exact user_id; we do fuzzy match client-side too)
    if (appliedFilters.userSearch) p.user_id = appliedFilters.userSearch;
    return p;
  }, [page, appliedFilters]);

  // ── Data fetch ─────────────────────────────────────────────────────────────
  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['admin', 'audit-logs', queryParams],
    queryFn: () => adminApi.getAuditLogs(queryParams),
    enabled: hasAccess,
    staleTime: 15_000,
    placeholderData: (prev) => prev,
  });

  const rawLogs: AuditLog[] = data?.logs ?? [];
  const total: number = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // ── Client-side date filter (backend has no date params) ──────────────────
  const logs = useMemo(() => {
    let result = rawLogs;

    if (appliedFilters.dateFrom) {
      const from = new Date(appliedFilters.dateFrom).getTime();
      result = result.filter((l) => new Date(l.created_at).getTime() >= from);
    }
    if (appliedFilters.dateTo) {
      // include the full day
      const to = new Date(appliedFilters.dateTo).getTime() + 86_400_000;
      result = result.filter((l) => new Date(l.created_at).getTime() < to);
    }

    return result;
  }, [rawLogs, appliedFilters.dateFrom, appliedFilters.dateTo]);

  // ── Handlers ───────────────────────────────────────────────────────────────

  const patchFilter = useCallback(
    (patch: Partial<Filters>) => setFilters((prev) => ({ ...prev, ...patch })),
    [],
  );

  function applyFilters() {
    setAppliedFilters({ ...filters });
    setPage(1);
    setExpandedId(null);
  }

  function clearFilters() {
    const empty = emptyFilters();
    setFilters(empty);
    setAppliedFilters(empty);
    setPage(1);
    setExpandedId(null);
  }

  const hasActiveFilters =
    appliedFilters.dateFrom ||
    appliedFilters.dateTo ||
    appliedFilters.userSearch ||
    appliedFilters.action ||
    appliedFilters.resourceType;

  function toggleRow(log: AuditLog) {
    if (expandedId === log.id) {
      setExpandedId(null);
    } else {
      setExpandedId(log.id);
    }
  }

  // ── Access gate ────────────────────────────────────────────────────────────

  if (!hasAccess) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-6 px-4 text-center">
        <div className="rounded-full bg-accent-red/10 border border-accent-red/30 p-5">
          <ShieldAlert size={40} className="text-accent-red" />
        </div>
        <div className="space-y-1">
          <h2 className="text-xl font-bold text-text-primary">Access Denied</h2>
          <p className="text-text-secondary text-sm max-w-sm">
            Audit Logs are restricted to{' '}
            <span className="text-accent-red font-semibold">Administrators</span> only.
          </p>
        </div>
        <Badge className="bg-accent-red/10 text-accent-red border border-accent-red/30 px-4 py-1.5 text-xs font-semibold uppercase tracking-wider">
          Administrators only
        </Badge>
      </div>
    );
  }

  // ── Render ─────────────────────────────────────────────────────────────────

  const COL_COUNT = 7; // timestamp, user, action, resource_type, resource_id, ip, details

  return (
    <div className="space-y-6">
      {/* ── Header ──────────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">Audit Logs</h1>
          <p className="text-text-secondary text-sm mt-1">
            Immutable record of all security-relevant platform actions
          </p>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => refetch()}
          disabled={isFetching}
          aria-label="Refresh audit logs"
        >
          <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
          Refresh
        </Button>
      </div>

      {/* ── Filters ─────────────────────────────────────────────────────── */}
      <Card padding="md">
        <div className="flex items-center gap-2 mb-4">
          <Filter size={14} className="text-text-muted" />
          <span className="text-sm font-semibold text-text-primary">Filters</span>
          {hasActiveFilters && (
            <span className="ml-auto inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30">
              Active
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3">
          {/* Date from */}
          <Input
            label="Date From"
            type="date"
            value={filters.dateFrom}
            onChange={(e) => patchFilter({ dateFrom: e.target.value })}
            aria-label="Filter from date"
          />

          {/* Date to */}
          <Input
            label="Date To"
            type="date"
            value={filters.dateTo}
            onChange={(e) => patchFilter({ dateTo: e.target.value })}
            aria-label="Filter to date"
          />

          {/* User search */}
          <Input
            label="User (ID or name)"
            placeholder="user UUID…"
            value={filters.userSearch}
            onChange={(e) => patchFilter({ userSearch: e.target.value })}
            startAdornment={<Search size={12} />}
            aria-label="Filter by user"
          />

          {/* Action */}
          <Select
            label="Action"
            value={filters.action}
            onChange={(e) => patchFilter({ action: e.target.value })}
            aria-label="Filter by action"
          >
            <option value="">All actions</option>
            {ACTION_OPTIONS.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </Select>

          {/* Resource type */}
          <Select
            label="Resource Type"
            value={filters.resourceType}
            onChange={(e) => patchFilter({ resourceType: e.target.value })}
            aria-label="Filter by resource type"
          >
            <option value="">All types</option>
            {RESOURCE_TYPE_OPTIONS.map((rt) => (
              <option key={rt} value={rt}>
                {rt}
              </option>
            ))}
          </Select>
        </div>

        {/* Filter action buttons */}
        <div className="flex items-center gap-2 mt-4">
          <Button variant="primary" size="sm" onClick={applyFilters}>
            Apply Filters
          </Button>
          {(filters.dateFrom ||
            filters.dateTo ||
            filters.userSearch ||
            filters.action ||
            filters.resourceType) && (
            <Button
              variant="ghost"
              size="sm"
              onClick={clearFilters}
              aria-label="Clear all filters"
            >
              <X size={12} />
              Clear Filters
            </Button>
          )}
        </div>
      </Card>

      {/* ── Summary strip ──────────────────────────────────────────────── */}
      {!isLoading && (
        <div className="flex items-center gap-3 text-xs text-text-muted">
          <ClipboardList size={13} className="shrink-0" />
          <span>
            {total.toLocaleString()} total entr{total === 1 ? 'y' : 'ies'}
            {hasActiveFilters ? ' (filtered)' : ''}
          </span>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={clearFilters}
              className="text-accent-cyan hover:text-accent-cyan/80 underline underline-offset-2 transition-colors"
            >
              Clear filters
            </button>
          )}
        </div>
      )}

      {/* ── Error ───────────────────────────────────────────────────────── */}
      {isError && !isLoading && (
        <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-4 flex items-center gap-3 text-accent-red text-sm">
          <ShieldAlert size={16} className="shrink-0" />
          <span>Failed to load audit logs.</span>
          <Button variant="danger" size="sm" onClick={() => refetch()} className="ml-auto">
            Retry
          </Button>
        </div>
      )}

      {/* ── Table ───────────────────────────────────────────────────────── */}
      {!isError && (
        <div
          className={clsx(
            'rounded-xl border border-border bg-bg-secondary overflow-hidden',
            isFetching && !isLoading && 'opacity-70 transition-opacity',
          )}
        >
          <div className="overflow-x-auto scrollbar-vydrax">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="border-b border-border">
                  {/* expand toggle */}
                  <th className="w-10 py-2.5 px-3" aria-label="Expand" />
                  <th className="py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted whitespace-nowrap">
                    Timestamp
                  </th>
                  <th className="py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted whitespace-nowrap">
                    User
                  </th>
                  <th className="py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted whitespace-nowrap">
                    Action
                  </th>
                  <th className="py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted whitespace-nowrap">
                    Resource Type
                  </th>
                  <th className="py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted whitespace-nowrap">
                    Resource ID
                  </th>
                  <th className="py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted whitespace-nowrap">
                    IP Address
                  </th>
                  <th className="py-2.5 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted">
                    Details
                  </th>
                </tr>
              </thead>

              <tbody>
                {isLoading ? (
                  /* Skeleton rows */
                  Array.from({ length: 10 }).map((_, i) => (
                    <tr key={`sk-${i}`} className="border-b border-border/40">
                      <td className="py-2.5 px-3">
                        <Skeleton className="h-4 w-4" />
                      </td>
                      {Array.from({ length: COL_COUNT }).map((_, j) => (
                        <td key={j} className="py-2.5 px-3">
                          <Skeleton className="h-4 w-full" />
                        </td>
                      ))}
                    </tr>
                  ))
                ) : logs.length === 0 ? (
                  <tr>
                    <td
                      colSpan={COL_COUNT + 1}
                      className="py-14 text-center text-text-muted"
                    >
                      <div className="flex flex-col items-center gap-2">
                        <ClipboardList size={28} className="opacity-30" />
                        <span className="text-sm">
                          {hasActiveFilters
                            ? 'No audit entries match the current filters.'
                            : 'No audit log entries found.'}
                        </span>
                      </div>
                    </td>
                  </tr>
                ) : (
                  logs.map((log) => {
                    const isExpanded = expandedId === log.id;
                    const detailsSnippet = log.details
                      ? truncateText(JSON.stringify(log.details), 60)
                      : null;

                    return (
                      <>
                        <tr
                          key={log.id}
                          onClick={() => toggleRow(log)}
                          className={clsx(
                            'border-b border-border/40 cursor-pointer transition-colors duration-100',
                            isExpanded
                              ? 'bg-bg-tertiary/80'
                              : 'hover:bg-bg-hover',
                          )}
                          aria-expanded={isExpanded}
                        >
                          {/* Expand toggle icon */}
                          <td className="py-2.5 px-3 text-text-muted" aria-hidden="true">
                            {isExpanded ? (
                              <ChevronUp size={13} />
                            ) : (
                              <ChevronDown size={13} />
                            )}
                          </td>

                          {/* Timestamp */}
                          <td className="py-2.5 px-3 whitespace-nowrap text-xs text-text-secondary font-mono">
                            {formatTimestamp(log.created_at, 'full')}
                          </td>

                          {/* User */}
                          <td className="py-2.5 px-3 max-w-[160px]">
                            {log.user_email ? (
                              <div className="min-w-0">
                                <p className="text-xs font-medium text-text-primary truncate">
                                  {log.user_email}
                                </p>
                              </div>
                            ) : (
                              <span className="text-xs text-text-muted">System</span>
                            )}
                          </td>

                          {/* Action */}
                          <td className="py-2.5 px-3 whitespace-nowrap">
                            <ActionBadge action={log.action} />
                          </td>

                          {/* Resource type */}
                          <td className="py-2.5 px-3">
                            {log.resource_type ? (
                              <span className="text-xs font-mono text-text-secondary bg-bg-tertiary border border-border/50 px-1.5 py-0.5 rounded">
                                {log.resource_type}
                              </span>
                            ) : (
                              <span className="text-xs text-text-muted">—</span>
                            )}
                          </td>

                          {/* Resource ID */}
                          <td className="py-2.5 px-3 max-w-[140px]">
                            <span className="text-xs text-text-muted font-mono truncate block">
                              {log.resource_id
                                ? truncateText(log.resource_id, 18)
                                : '—'}
                            </span>
                          </td>

                          {/* IP Address */}
                          <td className="py-2.5 px-3 whitespace-nowrap">
                            <span className="text-xs text-text-muted font-mono">
                              {log.ip_address ?? '—'}
                            </span>
                          </td>

                          {/* Details snippet */}
                          <td className="py-2.5 px-3 max-w-[220px]">
                            {detailsSnippet ? (
                              <span className="text-xs text-text-secondary font-mono truncate block">
                                {detailsSnippet}
                              </span>
                            ) : (
                              <span className="text-xs text-text-muted">—</span>
                            )}
                          </td>
                        </tr>

                        {/* Inline expansion */}
                        {isExpanded && (
                          <ExpandedRow
                            key={`${log.id}-expanded`}
                            log={log}
                            colSpan={COL_COUNT + 1}
                          />
                        )}
                      </>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* ── Pagination ──────────────────────────────────────────────── */}
          {!isLoading && total > 0 && (
            <div className="flex items-center justify-between gap-4 px-4 py-3 border-t border-border bg-bg-secondary">
              {/* Row count info */}
              <span className="text-xs text-text-muted">
                Page <span className="text-text-secondary font-medium">{page}</span>{' '}
                of{' '}
                <span className="text-text-secondary font-medium">{totalPages}</span>
                {' '}·{' '}
                <span className="text-text-secondary font-medium">
                  {total.toLocaleString()}
                </span>{' '}
                total
              </span>

              {/* Prev / Next */}
              <div className="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={page <= 1 || isFetching}
                  onClick={() => {
                    setPage((p) => Math.max(1, p - 1));
                    setExpandedId(null);
                  }}
                  aria-label="Previous page"
                >
                  <ChevronLeft size={14} />
                  Prev
                </Button>

                {/* Page number pills — show up to 5 around current */}
                <div className="hidden sm:flex items-center gap-1">
                  {Array.from({ length: totalPages }, (_, i) => i + 1)
                    .filter(
                      (p) =>
                        p === 1 ||
                        p === totalPages ||
                        Math.abs(p - page) <= 2,
                    )
                    .reduce<(number | 'gap')[]>((acc, p, i, arr) => {
                      if (i > 0 && p - (arr[i - 1] as number) > 1) acc.push('gap');
                      acc.push(p);
                      return acc;
                    }, [])
                    .map((item, idx) =>
                      item === 'gap' ? (
                        <span
                          key={`gap-${idx}`}
                          className="px-1 text-xs text-text-muted select-none"
                        >
                          …
                        </span>
                      ) : (
                        <button
                          key={item}
                          type="button"
                          onClick={() => {
                            setPage(item as number);
                            setExpandedId(null);
                          }}
                          className={clsx(
                            'w-7 h-7 rounded text-xs font-medium transition-colors',
                            item === page
                              ? 'bg-accent-green/20 text-accent-green border border-accent-green/40'
                              : 'text-text-muted hover:bg-bg-hover hover:text-text-primary',
                          )}
                          aria-current={item === page ? 'page' : undefined}
                          aria-label={`Page ${item}`}
                        >
                          {item}
                        </button>
                      ),
                    )}
                </div>

                <Button
                  variant="ghost"
                  size="sm"
                  disabled={page >= totalPages || isFetching}
                  onClick={() => {
                    setPage((p) => Math.min(totalPages, p + 1));
                    setExpandedId(null);
                  }}
                  aria-label="Next page"
                >
                  Next
                  <ChevronRight size={14} />
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Detail modal (triggered by double-click on mobile / button in future) */}
      <DetailModal log={modalLog} onClose={() => setModalLog(null)} />
    </div>
  );
}
