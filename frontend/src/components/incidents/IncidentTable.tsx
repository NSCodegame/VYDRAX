import React, { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle } from 'lucide-react';
import { Table } from '../ui/Table';
import { SeverityBadge, StatusBadge } from '../ui/Badge';
import type { TableColumn, SortState } from '../ui/Table';
import type { Incident } from '../../types';
import { format } from 'date-fns';

export interface IncidentTableProps {
  incidents: Incident[];
  isLoading: boolean;
  onRowClick?: (incident: Incident) => void;
}

type SortableKey = keyof Pick<
  Incident,
  'id' | 'title' | 'severity' | 'category' | 'camera_name' | 'verification_status' | 'created_at'
>;

// Severity sort order: CRITICAL > HIGH > MEDIUM > LOW > INFORMATIONAL
const SEVERITY_ORDER: Record<string, number> = {
  CRITICAL: 5,
  HIGH: 4,
  MEDIUM: 3,
  LOW: 2,
  INFORMATIONAL: 1,
  INFO: 1,
};

function sortIncidents(
  items: Incident[],
  sort: SortState | null,
): Incident[] {
  if (!sort) return items;

  return [...items].sort((a, b) => {
    const { key, direction } = sort;
    const mul = direction === 'asc' ? 1 : -1;

    if (key === 'severity') {
      const aOrder = SEVERITY_ORDER[a.severity] ?? 0;
      const bOrder = SEVERITY_ORDER[b.severity] ?? 0;
      return (aOrder - bOrder) * mul;
    }

    if (key === 'created_at') {
      return (
        (new Date(a.created_at).getTime() - new Date(b.created_at).getTime()) * mul
      );
    }

    const aVal = String((a as unknown as Record<string, unknown>)[key] ?? '').toLowerCase();
    const bVal = String((b as unknown as Record<string, unknown>)[key] ?? '').toLowerCase();
    if (aVal < bVal) return -1 * mul;
    if (aVal > bVal) return 1 * mul;
    return 0;
  });
}

/** Verification badge — maps VerificationStatus values to StatusBadge variants */
function VerificationBadge({ status }: { status: string }) {
  // Map UNDER_REVIEW and FALSE_POSITIVE to badge-friendly keys
  const displayMap: Record<string, string> = {
    PENDING: 'pending',
    CONFIRMED: 'confirmed',
    FALSE_POSITIVE: 'false_positive',
    UNDER_REVIEW: 'under_review',
  };
  const key = displayMap[status?.toUpperCase()] ?? status.toLowerCase();
  return <StatusBadge status={key} />;
}

/** Incident "workflow" status badge — derived from severity + verification. */
function IncidentStatusBadge({ incident }: { incident: Incident }) {
  // We derive a display status from verification_status and severity:
  // CONFIRMED + CRITICAL/HIGH → ACTIVE (red)
  // CONFIRMED + others → INVESTIGATING (amber)
  // FALSE_POSITIVE → RESOLVED (green)
  // PENDING → PENDING (amber)
  // UNDER_REVIEW → INVESTIGATING (amber)
  const { verification_status, severity } = incident;

  if (verification_status === 'FALSE_POSITIVE') {
    return <StatusBadge status="resolved" />;
  }
  if (verification_status === 'CONFIRMED') {
    if (severity === 'CRITICAL' || severity === 'HIGH') {
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium capitalize bg-accent-red/15 text-accent-red border border-accent-red/30">
          Active
        </span>
      );
    }
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium capitalize bg-accent-amber/15 text-accent-amber border border-accent-amber/30">
        Investigating
      </span>
    );
  }
  if (verification_status === 'UNDER_REVIEW') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium capitalize bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30">
        Investigating
      </span>
    );
  }
  // PENDING
  return <StatusBadge status="pending" />;
}

function formatDate(iso: string): string {
  try {
    return format(new Date(iso), 'dd MMM yyyy HH:mm');
  } catch {
    return iso;
  }
}

const COLUMNS: TableColumn<Incident>[] = [
  {
    key: 'id',
    header: 'ID',
    sortable: true,
    width: 'min-w-[180px]',
    cellClassName: 'font-mono text-xs text-text-muted',
    render: (row) => (
      <span className="font-mono text-xs text-accent-cyan/80 tracking-tight">
        {row.id}
      </span>
    ),
  },
  {
    key: 'title',
    header: 'Title',
    sortable: true,
    width: 'min-w-[200px]',
    render: (row) => (
      <span className="text-text-primary line-clamp-1 max-w-[280px]" title={row.title}>
        {row.title}
      </span>
    ),
  },
  {
    key: 'severity',
    header: 'Severity',
    sortable: true,
    width: 'w-28',
    render: (row) => <SeverityBadge severity={row.severity} />,
  },
  {
    key: 'category',
    header: 'Category',
    sortable: true,
    width: 'min-w-[140px]',
    render: (row) => (
      <span className="text-text-secondary text-xs capitalize">
        {row.category.replace(/_/g, ' ')}
      </span>
    ),
  },
  {
    key: 'camera_name',
    header: 'Camera',
    sortable: true,
    width: 'min-w-[120px]',
    render: (row) => (
      <span className="text-text-secondary text-xs">
        {row.camera_name ?? <span className="text-text-muted italic">—</span>}
      </span>
    ),
  },
  {
    key: 'status',
    header: 'Status',
    sortable: false,
    width: 'w-32',
    render: (row) => <IncidentStatusBadge incident={row} />,
  },
  {
    key: 'verification_status',
    header: 'Verification',
    sortable: true,
    width: 'w-32',
    render: (row) => <VerificationBadge status={row.verification_status} />,
  },
  {
    key: 'created_at',
    header: 'Created At',
    sortable: true,
    width: 'min-w-[160px]',
    cellClassName: 'text-xs text-text-muted whitespace-nowrap',
    render: (row) => formatDate(row.created_at),
  },
];

export function IncidentTable({
  incidents,
  isLoading,
  onRowClick,
}: IncidentTableProps) {
  const navigate = useNavigate();
  const [sort, setSort] = useState<SortState | null>({
    key: 'created_at',
    direction: 'desc',
  });

  const handleSort = (key: string) => {
    setSort((prev) => {
      if (prev?.key === key) {
        return { key, direction: prev.direction === 'asc' ? 'desc' : 'asc' };
      }
      return { key, direction: 'asc' };
    });
  };

  const sortedIncidents = useMemo(
    () => sortIncidents(incidents, sort),
    [incidents, sort],
  );

  const handleRowClick = (incident: Incident) => {
    if (onRowClick) {
      onRowClick(incident);
    } else {
      navigate(`/incidents/${incident.id}`);
    }
  };

  const emptyState = (
    <div className="flex flex-col items-center gap-3 py-16 text-text-muted">
      <AlertTriangle size={36} className="text-border opacity-60" />
      <p className="text-sm">No incidents found</p>
    </div>
  );

  return (
    <Table<Incident>
      columns={COLUMNS}
      data={sortedIncidents}
      rowKey={(row) => row.id}
      loading={isLoading}
      loadingRows={8}
      emptyState={emptyState}
      sort={sort}
      onSort={handleSort}
      onRowClick={handleRowClick}
    />
  );
}
