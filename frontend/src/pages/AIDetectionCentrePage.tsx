/**
 * AIDetectionCentrePage
 *
 * Displays the AI detection configuration, a live-refreshing recent
 * detections table, and summary statistics for the VYDRAX platform.
 *
 * Layout:
 *   - Demo mode banner (amber, shown when detections are simulated)
 *   - Page header
 *   - Statistics strip (4 stat cards)
 *   - Detection configuration grid (8 detector cards, read-only)
 *   - Recent detections table (sortable, 15 s auto-refresh)
 */

import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Info,
  RefreshCw,
  Activity,
  Eye,
  Flame,
  Package,
  Users,
  MapPin,
  Zap,
  TrendingUp,
  Shield,
  CheckCircle,
  XCircle,
} from 'lucide-react';

import { Badge, Card, Skeleton, Spinner, Table } from '../components/ui';
import type { TableColumn, SortState } from '../components/ui';

import { incidentsApi } from '../services/incidentsApi';
import type { Incident, IncidentListResponse } from '../types';

// ── Types ─────────────────────────────────────────────────────────────────────

interface DetectorConfig {
  id: string;
  name: string;
  description: string;
  icon: React.ReactNode;
  confidenceThreshold: number;
  isActive: boolean;
  /** True when backed by a real loaded model; false = demo/simulated. */
  isLive: boolean;
}

interface DetectionRow {
  id: string;
  detection_type: string;
  confidence: number;
  camera_name: string | null;
  location_name: string | null;
  timestamp: string;
  is_simulated: boolean;
}

// ── Detector catalogue ────────────────────────────────────────────────────────

const DETECTORS: DetectorConfig[] = [
  {
    id: 'person',
    name: 'Person Detection',
    description: 'Detects and tracks individual persons in the scene.',
    icon: <Eye className="h-5 w-5" />,
    confidenceThreshold: 0.75,
    isActive: true,
    isLive: false,
  },
  {
    id: 'pose_fall',
    name: 'Pose / Fall Analysis',
    description: 'Estimates human pose and flags potential fall events.',
    icon: <Activity className="h-5 w-5" />,
    confidenceThreshold: 0.70,
    isActive: true,
    isLive: false,
  },
  {
    id: 'fire_smoke',
    name: 'Fire & Smoke',
    description: 'Identifies fire or smoke present in the camera frame.',
    icon: <Flame className="h-5 w-5" />,
    confidenceThreshold: 0.80,
    isActive: true,
    isLive: false,
  },
  {
    id: 'abandoned_object',
    name: 'Abandoned Objects',
    description: 'Detects objects left unattended beyond a time threshold.',
    icon: <Package className="h-5 w-5" />,
    confidenceThreshold: 0.65,
    isActive: true,
    isLive: false,
  },
  {
    id: 'fight',
    name: 'Fight Detection',
    description: 'Recognises physical altercations using motion analysis.',
    icon: <Zap className="h-5 w-5" />,
    confidenceThreshold: 0.80,
    isActive: true,
    isLive: false,
  },
  {
    id: 'loitering',
    name: 'Loitering Detection',
    description: 'Flags individuals lingering in a zone beyond the dwell limit.',
    icon: <MapPin className="h-5 w-5" />,
    confidenceThreshold: 0.70,
    isActive: true,
    isLive: false,
  },
  {
    id: 'crowd',
    name: 'Crowd Analysis',
    description: 'Monitors crowd density and detects abnormal gatherings.',
    icon: <Users className="h-5 w-5" />,
    confidenceThreshold: 0.75,
    isActive: true,
    isLive: false,
  },
  {
    id: 'zone_intrusion',
    name: 'Zone Intrusion',
    description: 'Alerts when a person or object enters a restricted zone.',
    icon: <Shield className="h-5 w-5" />,
    confidenceThreshold: 0.85,
    isActive: true,
    isLive: false,
  },
];

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatTs(iso: string): string {
  try {
    return new Intl.DateTimeFormat(undefined, {
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

function humaniseCategory(raw: string): string {
  return raw
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Colour classes for the confidence percentage bar. */
function confidenceBarClass(pct: number): string {
  if (pct >= 80) return 'bg-accent-green';
  if (pct >= 60) return 'bg-accent-amber';
  return 'bg-accent-red';
}

function confidenceTextClass(pct: number): string {
  if (pct >= 80) return 'text-accent-green';
  if (pct >= 60) return 'text-accent-amber';
  return 'text-accent-red';
}

/** Convert an incident list to DetectionRow objects. */
function toDetectionRows(incidents: Incident[]): DetectionRow[] {
  return incidents.map((inc) => ({
    id: inc.id,
    detection_type: humaniseCategory(inc.category),
    confidence: inc.detection_confidence
      ? Math.round(inc.detection_confidence * 100)
      : 0,
    camera_name: inc.camera_name ?? null,
    location_name: inc.location_name ?? null,
    timestamp: inc.created_at,
    is_simulated: inc.is_demo,
  }));
}

// ── Sub-components ────────────────────────────────────────────────────────────

function StatCard({
  label,
  value,
  icon,
  accent,
  loading,
}: {
  label: string;
  value: number | string;
  icon: React.ReactNode;
  accent: 'green' | 'amber' | 'red' | 'cyan';
  loading: boolean;
}) {
  const accentMap = {
    green: 'text-accent-green bg-accent-green/10 border-accent-green/20',
    amber: 'text-accent-amber bg-accent-amber/10 border-accent-amber/20',
    red: 'text-accent-red bg-accent-red/10 border-accent-red/20',
    cyan: 'text-accent-cyan bg-accent-cyan/10 border-accent-cyan/20',
  };

  return (
    <div className="rounded-xl border border-border bg-bg-secondary p-4 flex items-center gap-4">
      <div
        className={[
          'flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border',
          accentMap[accent],
        ].join(' ')}
      >
        {icon}
      </div>
      <div className="min-w-0">
        <p className="text-xs text-text-muted uppercase tracking-wider truncate">{label}</p>
        {loading ? (
          <Skeleton className="mt-1 h-6 w-16" />
        ) : (
          <p className="mt-0.5 text-2xl font-bold text-text-primary leading-none">{value}</p>
        )}
      </div>
    </div>
  );
}

function DetectorCard({ detector }: { detector: DetectorConfig }) {
  return (
    <div className="rounded-xl border border-border bg-bg-secondary p-4 flex flex-col gap-3">
      {/* Header row */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span
            className={[
              'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg',
              detector.isActive
                ? 'bg-accent-green/10 text-accent-green'
                : 'bg-bg-tertiary text-text-muted',
            ].join(' ')}
          >
            {detector.icon}
          </span>
          <span className="text-sm font-semibold text-text-primary truncate">
            {detector.name}
          </span>
        </div>
        {/* Status badge */}
        <span
          className={[
            'shrink-0 inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-medium',
            detector.isActive
              ? 'bg-accent-green/10 text-accent-green border border-accent-green/20'
              : 'bg-bg-tertiary text-text-muted border border-border',
          ].join(' ')}
        >
          {detector.isActive ? (
            <CheckCircle className="h-3 w-3" aria-hidden />
          ) : (
            <XCircle className="h-3 w-3" aria-hidden />
          )}
          {detector.isActive ? 'Active' : 'Inactive'}
        </span>
      </div>

      {/* Description */}
      <p className="text-xs text-text-secondary leading-relaxed">{detector.description}</p>

      {/* Footer row: threshold + live/demo */}
      <div className="flex items-center justify-between gap-2 mt-auto">
        <span className="text-xs text-text-muted">
          Threshold:{' '}
          <span className="font-medium text-text-secondary">
            {Math.round(detector.confidenceThreshold * 100)}%
          </span>
        </span>
        <Badge
          className={
            detector.isLive
              ? 'bg-accent-cyan/10 text-accent-cyan border border-accent-cyan/20'
              : 'bg-accent-amber/10 text-accent-amber border border-accent-amber/20'
          }
        >
          {detector.isLive ? 'Live' : 'Demo Mode'}
        </Badge>
      </div>
    </div>
  );
}

function ConfidenceBar({ pct }: { pct: number }) {
  const clamped = Math.min(100, Math.max(0, pct));
  return (
    <div className="flex items-center gap-2">
      <div className="relative h-1.5 w-20 overflow-hidden rounded-full bg-bg-tertiary">
        <div
          className={['absolute inset-y-0 left-0 rounded-full', confidenceBarClass(clamped)].join(' ')}
          style={{ width: `${clamped}%` }}
          role="meter"
          aria-valuenow={clamped}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`${clamped}% confidence`}
        />
      </div>
      <span className={['text-xs font-medium tabular-nums', confidenceTextClass(clamped)].join(' ')}>
        {clamped}%
      </span>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function AIDetectionCentrePage() {
  const [sort, setSort] = useState<SortState | null>({
    key: 'timestamp',
    direction: 'desc',
  });

  // ── Data fetching ────────────────────────────────────────────────────────────

  const {
    data: incidentData,
    isLoading,
    isError,
    dataUpdatedAt,
    refetch,
    isFetching,
  } = useQuery<IncidentListResponse>({
    queryKey: ['ai-detections', 'list'],
    queryFn: () =>
      incidentsApi.list({ page: 1, page_size: 50 }),
    refetchInterval: 15_000,
    staleTime: 10_000,
  });

  // ── Derived data ─────────────────────────────────────────────────────────────

  const allRows: DetectionRow[] = useMemo(
    () => toDetectionRows(incidentData?.items ?? []),
    [incidentData],
  );

  const isDemoMode = allRows.some((r) => r.is_simulated);

  const today = new Date().toDateString();
  const totalToday = allRows.filter(
    (r) => new Date(r.timestamp).toDateString() === today,
  ).length;
  const highConfidence = allRows.filter((r) => r.confidence > 80).length;
  const demoDetections = allRows.filter((r) => r.is_simulated).length;
  const activeModels = DETECTORS.filter((d) => d.isActive).length;

  // Sort rows
  const sortedRows = useMemo(() => {
    if (!sort) return allRows;
    return [...allRows].sort((a, b) => {
      let av: string | number = '';
      let bv: string | number = '';
      switch (sort.key) {
        case 'detection_type':
          av = a.detection_type;
          bv = b.detection_type;
          break;
        case 'confidence':
          av = a.confidence;
          bv = b.confidence;
          break;
        case 'camera':
          av = a.camera_name ?? '';
          bv = b.camera_name ?? '';
          break;
        case 'location':
          av = a.location_name ?? '';
          bv = b.location_name ?? '';
          break;
        case 'timestamp':
          av = a.timestamp;
          bv = b.timestamp;
          break;
        default:
          return 0;
      }
      const cmp = av < bv ? -1 : av > bv ? 1 : 0;
      return sort.direction === 'asc' ? cmp : -cmp;
    });
  }, [allRows, sort]);

  function handleSort(key: string) {
    setSort((prev) =>
      prev?.key === key
        ? { key, direction: prev.direction === 'asc' ? 'desc' : 'asc' }
        : { key, direction: 'asc' },
    );
  }

  const lastUpdated = dataUpdatedAt > 0
    ? new Date(dataUpdatedAt).toLocaleTimeString(undefined, {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      })
    : null;

  // ── Table columns ─────────────────────────────────────────────────────────────

  const columns: TableColumn<DetectionRow>[] = [
    {
      key: 'detection_type',
      header: 'Detection Type',
      sortable: true,
      render: (row) => (
        <span className="font-medium text-text-primary">{row.detection_type}</span>
      ),
    },
    {
      key: 'confidence',
      header: 'Confidence',
      sortable: true,
      render: (row) => <ConfidenceBar pct={row.confidence} />,
    },
    {
      key: 'camera',
      header: 'Camera',
      sortable: true,
      render: (row) => (
        <span className="text-text-secondary">
          {row.camera_name ?? <span className="text-text-muted italic">—</span>}
        </span>
      ),
    },
    {
      key: 'location',
      header: 'Location',
      sortable: true,
      render: (row) => (
        <span className="text-text-secondary">
          {row.location_name ?? <span className="text-text-muted italic">—</span>}
        </span>
      ),
    },
    {
      key: 'timestamp',
      header: 'Timestamp',
      sortable: true,
      render: (row) => (
        <span className="text-xs text-text-muted tabular-nums">{formatTs(row.timestamp)}</span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) =>
        row.is_simulated ? (
          <span className="inline-flex items-center rounded px-2 py-0.5 text-xs font-semibold uppercase tracking-wider bg-accent-amber/10 text-accent-amber border border-accent-amber/20">
            DEMO
          </span>
        ) : (
          <span className="inline-flex items-center rounded px-2 py-0.5 text-xs font-semibold uppercase tracking-wider bg-accent-green/10 text-accent-green border border-accent-green/20">
            LIVE
          </span>
        ),
    },
  ];

  // ── Render ─────────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-6">

      {/* ── Demo mode banner ──────────────────────────────────────────────────── */}
      {isDemoMode && (
        <div
          role="status"
          aria-label="Demo mode notice"
          className="flex items-start gap-3 rounded-lg border border-accent-amber/40 bg-accent-amber/8 px-4 py-3"
          style={{ backgroundColor: 'rgba(255, 179, 0, 0.08)' }}
        >
          <AlertTriangle
            className="mt-0.5 h-4 w-4 shrink-0 text-accent-amber"
            aria-hidden="true"
          />
          <div className="text-sm">
            <span className="font-semibold text-accent-amber">Demo Mode Active — </span>
            <span className="text-text-secondary">
              The system is operating with simulated detections. No live camera
              feed is connected. Displayed results are generated by the VYDRAX
              demo engine and do not represent real-world threat events.
            </span>
          </div>
        </div>
      )}

      {/* ── Page header ──────────────────────────────────────────────────────── */}
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">AI Detection Centre</h1>
          <p className="mt-0.5 text-sm text-text-secondary">
            AI-powered threat detection and activity analysis
            {lastUpdated && (
              <span className="ml-2 text-text-tertiary">
                · Last updated {lastUpdated}
              </span>
            )}
          </p>
        </div>

        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="mt-3 sm:mt-0 inline-flex items-center gap-1.5 rounded-lg border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:border-accent-green/30 hover:text-text-primary disabled:opacity-50"
          aria-label="Refresh detections"
        >
          {isFetching ? (
            <Spinner size="xs" />
          ) : (
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          Refresh
        </button>
      </div>

      {/* ── Error banner ──────────────────────────────────────────────────────── */}
      {isError && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border border-accent-red/30 bg-accent-red/5 px-4 py-3"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent-red" aria-hidden="true" />
          <div className="text-sm">
            <p className="font-semibold text-accent-red">Failed to load detections</p>
            <p className="mt-0.5 text-text-secondary">
              Could not reach the detections endpoint. Data shown may be stale.{' '}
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

      {/* ── Statistics strip ─────────────────────────────────────────────────── */}
      <section
        aria-label="Detection statistics"
        className="grid grid-cols-2 gap-3 lg:grid-cols-4"
      >
        <StatCard
          label="Total Detections Today"
          value={totalToday}
          icon={<TrendingUp className="h-5 w-5" />}
          accent="cyan"
          loading={isLoading}
        />
        <StatCard
          label="High Confidence (>80%)"
          value={highConfidence}
          icon={<CheckCircle className="h-5 w-5" />}
          accent="green"
          loading={isLoading}
        />
        <StatCard
          label="Demo Detections"
          value={demoDetections}
          icon={<AlertTriangle className="h-5 w-5" />}
          accent="amber"
          loading={isLoading}
        />
        <StatCard
          label="Active Models"
          value={activeModels}
          icon={<Activity className="h-5 w-5" />}
          accent="green"
          loading={false}
        />
      </section>

      {/* ── Detection configuration ───────────────────────────────────────────── */}
      <section aria-label="Detection configuration">
        <Card padding="lg">
          <Card.Header>
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                Detection Configuration
              </h2>
              <p className="mt-0.5 text-xs text-text-muted">
                Read-only view of active AI detectors and their thresholds
              </p>
            </div>
          </Card.Header>
          <Card.Body>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {DETECTORS.map((detector) => (
                <DetectorCard key={detector.id} detector={detector} />
              ))}
            </div>
          </Card.Body>
        </Card>
      </section>

      {/* ── Recent detections table ───────────────────────────────────────────── */}
      <section aria-label="Recent detections">
        <Card padding="lg">
          <Card.Header>
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                Recent Detections
              </h2>
              <p className="mt-0.5 text-xs text-text-muted">
                Auto-refreshes every 15 seconds · {sortedRows.length} record
                {sortedRows.length !== 1 ? 's' : ''}
              </p>
            </div>
          </Card.Header>
          <Card.Body>
            <Table<DetectionRow>
              columns={columns}
              data={sortedRows}
              rowKey={(row) => row.id}
              loading={isLoading}
              loadingRows={8}
              sort={sort}
              onSort={handleSort}
              emptyState={
                <div className="flex flex-col items-center gap-2 py-8 text-text-muted">
                  <Activity className="h-8 w-8 opacity-30" aria-hidden="true" />
                  <p className="text-sm">No detections found</p>
                  <p className="text-xs opacity-60">
                    Detections appear here as the AI engine processes video streams.
                  </p>
                </div>
              }
            />
          </Card.Body>
        </Card>
      </section>
    </div>
  );
}
