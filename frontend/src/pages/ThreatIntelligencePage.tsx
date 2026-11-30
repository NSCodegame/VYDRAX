/**
 * ThreatIntelligencePage
 *
 * Presents VYDRAX's AI threat-scoring methodology alongside live risk
 * metrics, a table of recent high-severity detections, and a read-only
 * view of the system's configurable AI thresholds.
 *
 * Layout:
 *   - Page header
 *   - Threat scoring explainer card  (R13.6 — decision support notice)
 *   - Risk summary cards strip       (4 stat cards)
 *   - Recent high-confidence detections table
 *   - Configurable thresholds display (read-only, links to System Settings)
 */

import { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Info,
  Shield,
  Target,
  Camera,
  TrendingUp,
  Settings,
  ArrowRight,
} from 'lucide-react';

import { Badge, SeverityBadge, StatusBadge, Card, Skeleton, Table } from '../components/ui';
import type { TableColumn } from '../components/ui';

import { dashboardApi } from '../services/dashboardApi';
import { incidentsApi } from '../services/incidentsApi';
import { adminApi } from '../services/adminApi';
import type { Incident, DashboardOverview, IncidentListResponse, SystemSetting } from '../types';

// ── Scoring table data ────────────────────────────────────────────────────────

interface SeverityRow {
  level: string;
  weight: string;
  multiplier: number;
  example: string;
}

const SEVERITY_SCALE: SeverityRow[] = [
  {
    level: 'INFORMATIONAL',
    weight: '0.1×',
    multiplier: 0.1,
    example: 'Routine motion, low-risk zone entry',
  },
  {
    level: 'LOW',
    weight: '0.3×',
    multiplier: 0.3,
    example: 'Loitering, brief perimeter proximity',
  },
  {
    level: 'MEDIUM',
    weight: '0.5×',
    multiplier: 0.5,
    example: 'Crowd anomaly, abandoned object',
  },
  {
    level: 'HIGH',
    weight: '0.75×',
    multiplier: 0.75,
    example: 'Fight detected, fall event, smoke',
  },
  {
    level: 'CRITICAL',
    weight: '1.0×',
    multiplier: 1.0,
    example: 'Weapon, confirmed fire, intrusion',
  },
];

/** Tailwind bar fill per severity for the visual scale. */
const SEVERITY_BAR_CLASS: Record<string, string> = {
  INFORMATIONAL: 'bg-[#6b7cff]',
  LOW:           'bg-accent-cyan',
  MEDIUM:        'bg-accent-amber',
  HIGH:          'bg-[#ff6b35]',
  CRITICAL:      'bg-accent-red',
};

/** Human-readable threshold setting keys. */
const THRESHOLD_KEYS: { key: string; label: string; description: string }[] = [
  {
    key: 'confidence_threshold',
    label: 'Confidence Threshold',
    description: 'Minimum detector confidence required to generate an incident (0–1).',
  },
  {
    key: 'detection_sensitivity',
    label: 'Detection Sensitivity',
    description: 'General sensitivity of the AI pipeline — higher values increase detections but may raise false-positive rate.',
  },
  {
    key: 'alert_severity_threshold',
    label: 'Alert Severity Threshold',
    description: 'Minimum incident severity that triggers a real-time notification.',
  },
  {
    key: 'frame_sample_rate',
    label: 'Frame Sample Rate',
    description: 'Frames analysed per second during video processing; higher rates improve recall.',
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

/** Avg confidence across a list of incidents (0–100 %). */
function avgConfidencePct(incidents: Incident[]): number {
  const withConf = incidents.filter((i) => i.detection_confidence != null);
  if (withConf.length === 0) return 0;
  const sum = withConf.reduce((acc, i) => acc + (i.detection_confidence ?? 0), 0);
  return Math.round((sum / withConf.length) * 100);
}

/** Camera name with the most incidents in the list. */
function highestRiskCamera(incidents: Incident[]): string {
  const counts: Record<string, number> = {};
  for (const inc of incidents) {
    const cam = inc.camera_name ?? '—';
    counts[cam] = (counts[cam] ?? 0) + 1;
  }
  const entries = Object.entries(counts);
  if (entries.length === 0) return '—';
  return entries.sort((a, b) => b[1] - a[1])[0][0];
}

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

// ── Sub-components ────────────────────────────────────────────────────────────

function StatCard({
  label,
  value,
  icon,
  accent,
  loading,
  subtext,
}: {
  label: string;
  value: React.ReactNode;
  icon: React.ReactNode;
  accent: 'green' | 'amber' | 'red' | 'cyan';
  loading: boolean;
  subtext?: string;
}) {
  const accentMap = {
    green: 'text-accent-green bg-accent-green/10 border-accent-green/20',
    amber: 'text-accent-amber bg-accent-amber/10 border-accent-amber/20',
    red:   'text-accent-red bg-accent-red/10 border-accent-red/20',
    cyan:  'text-accent-cyan bg-accent-cyan/10 border-accent-cyan/20',
  };

  return (
    <div className="rounded-xl border border-border bg-bg-secondary p-4 flex items-start gap-4">
      <div
        className={[
          'flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border',
          accentMap[accent],
        ].join(' ')}
      >
        {icon}
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-xs text-text-muted uppercase tracking-wider truncate">{label}</p>
        {loading ? (
          <Skeleton className="mt-1 h-6 w-20" />
        ) : (
          <p className="mt-0.5 text-2xl font-bold text-text-primary leading-none">{value}</p>
        )}
        {subtext && !loading && (
          <p className="mt-1 text-xs text-text-muted truncate">{subtext}</p>
        )}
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

// ── Main Page ─────────────────────────────────────────────────────────────────

export function ThreatIntelligencePage() {

  // ── Data fetching ─────────────────────────────────────────────────────────

  const { data: overview, isLoading: overviewLoading } = useQuery<DashboardOverview>({
    queryKey: ['dashboard', 'overview'],
    queryFn: dashboardApi.getOverview,
    staleTime: 30_000,
  });

  const { data: highIncidentData, isLoading: highLoading } = useQuery<IncidentListResponse>({
    queryKey: ['incidents', 'threat-intel', 'HIGH'],
    queryFn: () => incidentsApi.list({ severity: 'HIGH', page_size: 20 }),
    staleTime: 30_000,
  });

  const { data: criticalIncidentData, isLoading: criticalLoading } = useQuery<IncidentListResponse>({
    queryKey: ['incidents', 'threat-intel', 'CRITICAL'],
    queryFn: () => incidentsApi.list({ severity: 'CRITICAL', page_size: 20 }),
    staleTime: 30_000,
  });

  const { data: settings, isLoading: settingsLoading } = useQuery<SystemSetting[]>({
    queryKey: ['admin', 'settings'],
    queryFn: adminApi.getSettings,
    staleTime: 60_000,
  });

  // ── Derived data ──────────────────────────────────────────────────────────

  const highIncidents = highIncidentData?.items ?? [];
  const criticalIncidents = criticalIncidentData?.items ?? [];

  /**
   * Merge HIGH + CRITICAL, deduplicate by ID, sort newest-first.
   * We only fetch the two separate lists to stay within the available API
   * filter parameters; a combined query would need backend support.
   */
  const allHighSeverity: Incident[] = useMemo(() => {
    const seen = new Set<string>();
    const merged: Incident[] = [];
    for (const inc of [...highIncidents, ...criticalIncidents]) {
      if (!seen.has(inc.id)) {
        seen.add(inc.id);
        merged.push(inc);
      }
    }
    return merged.sort(
      (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
    );
  }, [highIncidents, criticalIncidents]);

  const tableLoading = highLoading || criticalLoading;

  // Risk summary card values
  const totalActiveThreats = (overview?.active_incidents ?? 0);
  const avgConf = avgConfidencePct(allHighSeverity);
  const highestCamera = highestRiskCamera(allHighSeverity);

  // Detection accuracy: use the analytics notification_delivery_rate as a
  // proxy; fall back to a simple high-confidence ratio if not available.
  const detectionAccuracyPct = useMemo(() => {
    if (allHighSeverity.length === 0) return 0;
    const confirmed = allHighSeverity.filter(
      (i) => i.verification_status === 'CONFIRMED',
    ).length;
    const verifiable = allHighSeverity.filter(
      (i) => i.verification_status === 'CONFIRMED' || i.verification_status === 'FALSE_POSITIVE',
    ).length;
    if (verifiable === 0) return null; // not enough data
    return Math.round((confirmed / verifiable) * 100);
  }, [allHighSeverity]);

  // Build a lookup from settings key → value
  const settingsMap = useMemo<Record<string, string>>(() => {
    if (!settings) return {};
    return Object.fromEntries(
      (settings as SystemSetting[]).map((s) => [s.key, s.value ?? '—']),
    );
  }, [settings]);

  // ── Table columns ─────────────────────────────────────────────────────────

  const columns: TableColumn<Incident>[] = [
    {
      key: 'id',
      header: 'Incident ID',
      render: (row) => (
        <Link
          to={`/incidents/${row.id}`}
          className="font-mono text-xs text-accent-cyan hover:text-accent-cyan/80 transition-colors"
        >
          {row.id}
        </Link>
      ),
      width: 'min-w-[180px]',
    },
    {
      key: 'category',
      header: 'Category',
      render: (row) => (
        <span className="text-sm text-text-primary">{humaniseCategory(row.category)}</span>
      ),
    },
    {
      key: 'severity',
      header: 'Severity',
      render: (row) => <SeverityBadge severity={row.severity} />,
    },
    {
      key: 'confidence',
      header: 'Confidence',
      render: (row) => {
        const pct = row.detection_confidence != null
          ? Math.round(row.detection_confidence * 100)
          : 0;
        return <ConfidenceBar pct={pct} />;
      },
    },
    {
      key: 'camera',
      header: 'Camera',
      render: (row) => (
        <span className="text-sm text-text-secondary">{row.camera_name ?? '—'}</span>
      ),
    },
    {
      key: 'created_at',
      header: 'Timestamp',
      render: (row) => (
        <span className="text-xs text-text-muted tabular-nums">{formatTs(row.created_at)}</span>
      ),
    },
    {
      key: 'verification_status',
      header: 'Verification',
      render: (row) => <StatusBadge status={row.verification_status} />,
    },
  ];

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-6">

      {/* ── Page header ─────────────────────────────────────────────────────── */}
      <div>
        <h1 className="text-2xl font-bold text-text-primary">Threat Intelligence</h1>
        <p className="mt-0.5 text-sm text-text-secondary">
          AI-generated threat assessments and risk analysis
        </p>
      </div>

      {/* ── Threat scoring explainer ─────────────────────────────────────────── */}
      <section aria-label="Threat scoring methodology">
        <Card padding="lg">
          <Card.Header>
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-cyan/10 text-accent-cyan">
                <Target className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-text-primary">
                  Threat Scoring Methodology
                </h2>
                <p className="text-xs text-text-muted">
                  How VYDRAX converts raw AI detections into a threat level
                </p>
              </div>
            </div>
          </Card.Header>
          <Card.Body>
            <div className="flex flex-col gap-5">

              {/* Formula callout */}
              <div className="rounded-lg border border-accent-cyan/20 bg-accent-cyan/5 px-4 py-3">
                <p className="text-sm text-text-secondary">
                  <span className="font-semibold text-accent-cyan">Threat Level</span>
                  {' = '}
                  <span className="font-mono text-text-primary">Confidence Score</span>
                  {' × '}
                  <span className="font-mono text-text-primary">Severity Weight</span>
                </p>
                <p className="mt-1 text-xs text-text-muted">
                  The detector confidence (0–1) is multiplied by the severity weight to
                  produce a normalised threat score used for prioritisation and alerting.
                </p>
              </div>

              {/* Severity scale table */}
              <div className="overflow-x-auto">
                <table className="w-full text-sm border-collapse">
                  <thead>
                    <tr className="border-b border-border">
                      <th className="py-2 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted">
                        Severity
                      </th>
                      <th className="py-2 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted">
                        Weight
                      </th>
                      <th className="py-2 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted w-36">
                        Visual Scale
                      </th>
                      <th className="py-2 px-3 text-left text-xs font-semibold uppercase tracking-wider text-text-muted">
                        Typical Events
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {SEVERITY_SCALE.map((row) => (
                      <tr key={row.level} className="border-b border-border/40 hover:bg-bg-tertiary/50">
                        <td className="py-2.5 px-3">
                          <SeverityBadge severity={row.level} />
                        </td>
                        <td className="py-2.5 px-3">
                          <span className="font-mono text-sm font-semibold text-text-primary">
                            {row.weight}
                          </span>
                        </td>
                        <td className="py-2.5 px-3">
                          <div className="relative h-2 w-28 overflow-hidden rounded-full bg-bg-tertiary">
                            <div
                              className={[
                                'absolute inset-y-0 left-0 rounded-full',
                                SEVERITY_BAR_CLASS[row.level] ?? 'bg-text-muted',
                              ].join(' ')}
                              style={{ width: `${row.multiplier * 100}%` }}
                              role="meter"
                              aria-valuenow={row.multiplier * 100}
                              aria-valuemin={0}
                              aria-valuemax={100}
                              aria-label={`${row.level} weight ${row.weight}`}
                            />
                          </div>
                        </td>
                        <td className="py-2.5 px-3 text-xs text-text-secondary">
                          {row.example}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* R13.6 decision-support notice */}
              <div
                role="note"
                aria-label="Decision support notice"
                className="flex items-start gap-3 rounded-lg border border-accent-amber/30 bg-accent-amber/5 px-4 py-3"
              >
                <Info
                  className="mt-0.5 h-4 w-4 shrink-0 text-accent-amber"
                  aria-hidden="true"
                />
                <p className="text-xs text-text-secondary leading-relaxed">
                  <span className="font-semibold text-accent-amber">Decision Support Only — </span>
                  All detections produced by the VYDRAX AI pipeline are presented as
                  decision-support information. They do not constitute confirmed evidence
                  of a security event and must be reviewed and verified by a qualified
                  operator before any action is taken (R13.6).
                </p>
              </div>
            </div>
          </Card.Body>
        </Card>
      </section>

      {/* ── Risk summary cards ────────────────────────────────────────────────── */}
      <section
        aria-label="Risk summary statistics"
        className="grid grid-cols-2 gap-3 lg:grid-cols-4"
      >
        <StatCard
          label="Total Active Threats"
          value={totalActiveThreats}
          icon={<Shield className="h-5 w-5" />}
          accent="red"
          loading={overviewLoading}
          subtext="High + Critical incidents"
        />
        <StatCard
          label="Avg Confidence Score"
          value={`${avgConf}%`}
          icon={<TrendingUp className="h-5 w-5" />}
          accent="cyan"
          loading={tableLoading}
          subtext="Across high-severity detections"
        />
        <StatCard
          label="Highest Risk Camera"
          value={highestCamera}
          icon={<Camera className="h-5 w-5" />}
          accent="amber"
          loading={tableLoading}
          subtext="Most incident reports"
        />
        <StatCard
          label="Detection Accuracy"
          value={
            detectionAccuracyPct === null
              ? 'N/A'
              : `${detectionAccuracyPct}%`
          }
          icon={<AlertTriangle className="h-5 w-5" />}
          accent="green"
          loading={tableLoading}
          subtext={
            detectionAccuracyPct === null
              ? 'Insufficient verified data'
              : 'Confirmed vs. false positives'
          }
        />
      </section>

      {/* ── Recent high-confidence detections ────────────────────────────────── */}
      <section aria-label="Recent high-severity detections">
        <Card padding="lg">
          <Card.Header
            action={
              <div className="flex items-center gap-2">
                <Badge className="border-accent-red/30 bg-accent-red/10 text-accent-red">
                  HIGH + CRITICAL
                </Badge>
                <span className="text-xs text-text-muted tabular-nums">
                  {allHighSeverity.length} record{allHighSeverity.length !== 1 ? 's' : ''}
                </span>
              </div>
            }
          >
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                Recent High-Severity Detections
              </h2>
              <p className="mt-0.5 text-xs text-text-muted">
                Incidents with severity HIGH or CRITICAL — click an ID to view details
              </p>
            </div>
          </Card.Header>
          <Card.Body>
            <Table<Incident>
              columns={columns}
              data={allHighSeverity}
              rowKey={(row) => row.id}
              loading={tableLoading}
              loadingRows={8}
              emptyState={
                <div className="flex flex-col items-center gap-2 py-8 text-text-muted">
                  <Shield className="h-8 w-8 opacity-30" aria-hidden="true" />
                  <p className="text-sm">No high-severity incidents found</p>
                  <p className="text-xs opacity-60">
                    HIGH and CRITICAL detections will appear here as the AI engine processes events.
                  </p>
                </div>
              }
            />
          </Card.Body>
        </Card>
      </section>

      {/* ── Configurable thresholds ───────────────────────────────────────────── */}
      <section aria-label="AI threshold configuration">
        <Card padding="lg">
          <Card.Header
            action={
              <Link
                to="/settings"
                className="inline-flex items-center gap-1 text-xs text-accent-cyan hover:text-accent-cyan/80 transition-colors"
                aria-label="Go to System Settings to edit thresholds"
              >
                Edit in Settings
                <ArrowRight className="h-3 w-3" aria-hidden="true" />
              </Link>
            }
          >
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-bg-tertiary text-text-muted">
                <Settings className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-text-primary">
                  Configurable AI Thresholds
                </h2>
                <p className="text-xs text-text-muted">
                  Read-only — changes must be made in{' '}
                  <Link
                    to="/settings"
                    className="text-accent-cyan hover:text-accent-cyan/80 transition-colors"
                  >
                    System Settings
                  </Link>
                </p>
              </div>
            </div>
          </Card.Header>
          <Card.Body>
            {settingsLoading ? (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {THRESHOLD_KEYS.map((t) => (
                  <div
                    key={t.key}
                    className="rounded-lg border border-border bg-bg-secondary p-4"
                  >
                    <Skeleton className="h-3 w-32 mb-2" />
                    <Skeleton className="h-6 w-20 mb-1" />
                    <Skeleton className="h-3 w-full" />
                  </div>
                ))}
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {THRESHOLD_KEYS.map((t) => {
                  const val = settingsMap[t.key];
                  const hasValue = val !== undefined && val !== '—';
                  return (
                    <div
                      key={t.key}
                      className="rounded-lg border border-border bg-bg-secondary p-4 flex flex-col gap-1.5"
                    >
                      <p className="text-xs font-semibold uppercase tracking-wider text-text-muted">
                        {t.label}
                      </p>
                      <p
                        className={[
                          'text-xl font-bold font-mono',
                          hasValue ? 'text-text-primary' : 'text-text-muted italic',
                        ].join(' ')}
                      >
                        {hasValue ? val : 'Not set'}
                      </p>
                      <p className="text-xs text-text-muted leading-relaxed">{t.description}</p>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Note linking to settings */}
            <div className="mt-4 flex items-start gap-2 rounded-lg border border-border bg-bg-secondary px-4 py-3">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />
              <p className="text-xs text-text-muted leading-relaxed">
                These thresholds control the AI pipeline's detection behaviour. To adjust
                them, go to{' '}
                <Link
                  to="/settings"
                  className="text-accent-cyan hover:text-accent-cyan/80 transition-colors"
                >
                  System Settings → AI Configuration
                </Link>
                . Changes take effect on the next video processing cycle.
              </p>
            </div>
          </Card.Body>
        </Card>
      </section>

    </div>
  );
}

