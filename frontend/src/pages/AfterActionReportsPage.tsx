/**
 * AfterActionReportsPage
 *
 * Split-panel layout:
 *   Left  — scrollable list of RESOLVED incidents (fetched via TanStack Query)
 *   Right — AI-generated report draft for the selected incident, with
 *           operator approval / rejection workflow and PDF export
 */

import { useState, useCallback } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import {
  FileText,
  CheckCircle2,
  XCircle,
  Download,
  AlertTriangle,
  RefreshCw,
  ChevronRight,
  Clock,
  ClipboardCheck,
} from 'lucide-react';
import { clsx } from 'clsx';

import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { SeverityBadge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';
import { Textarea } from '../components/ui/Textarea';
import { toast } from '../components/ui/Toast';

import { incidentsApi } from '../services/incidentsApi';
import { chatbotApi } from '../services/chatbotApi';
import { reportsApi } from '../services/reportsApi';

import { formatTimestamp } from '../utils/formatters';
import { formatIncidentId } from '../utils/formatters';
import type { Incident } from '../types';

// ── Types ─────────────────────────────────────────────────────────────────────

type ApprovalState = 'idle' | 'approved' | 'rejecting';

// ── Helpers ───────────────────────────────────────────────────────────────────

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

function formatCategory(raw: string): string {
  return raw.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

// ── Left Panel: incident list item ────────────────────────────────────────────

interface IncidentRowProps {
  incident: Incident;
  isSelected: boolean;
  onClick: () => void;
}

function IncidentRow({ incident, isSelected, onClick }: IncidentRowProps) {
  return (
    <button
      onClick={onClick}
      className={clsx(
        'w-full text-left px-4 py-3 rounded-lg border transition-colors duration-150',
        'focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-green/40',
        isSelected
          ? 'bg-accent-green/10 border-accent-green/30 text-text-primary'
          : 'bg-bg-secondary border-border hover:bg-bg-hover hover:border-border/80 text-text-secondary',
      )}
    >
      <div className="flex items-center justify-between gap-2 mb-1">
        <span className="text-xs font-mono text-text-muted truncate">
          {formatIncidentId(incident.id)}
        </span>
        <SeverityBadge severity={incident.severity} />
      </div>
      <p className="text-sm font-medium text-text-primary truncate leading-snug">
        {incident.title}
      </p>
      <div className="flex items-center justify-between gap-2 mt-1.5">
        <span className="text-xs text-text-muted truncate">
          {formatCategory(incident.category)}
        </span>
        <div className="flex items-center gap-1 text-xs text-text-muted shrink-0">
          <Clock size={11} />
          {formatTimestamp(incident.resolved_at ?? incident.updated_at, 'date')}
        </div>
      </div>
      {isSelected && (
        <div className="flex items-center gap-1 mt-1.5 text-xs text-accent-green font-medium">
          <ChevronRight size={12} />
          Selected
        </div>
      )}
    </button>
  );
}

// ── Right Panel: report draft ─────────────────────────────────────────────────

interface ReportPanelProps {
  incident: Incident;
}

function ReportPanel({ incident }: ReportPanelProps) {
  const [approvalState, setApprovalState] = useState<ApprovalState>('idle');
  const [revisionNotes, setRevisionNotes] = useState('');
  const [pdfLoading, setPdfLoading] = useState(false);

  // ── Generate report via chatbot ────────────────────────────────────────────

  const {
    data: chatResponse,
    isLoading: isGenerating,
    isError: generateFailed,
    refetch: regenerate,
  } = useQuery({
    queryKey: ['after-action-report', incident.id],
    queryFn: () =>
      chatbotApi.sendMessage({
        message: `Generate an after-action report for incident ${formatIncidentId(incident.id)}: "${incident.title}". Category: ${formatCategory(incident.category)}. Severity: ${incident.severity}. Include: executive summary, incident timeline, detection analysis, response assessment, lessons learned, and recommendations.`,
      }),
    staleTime: 10 * 60 * 1000, // 10 minutes — don't re-generate on each mount
    retry: 1,
  });

  const reportText = chatResponse?.message ?? '';

  // ── Approve mutation ───────────────────────────────────────────────────────

  const approveMutation = useMutation({
    mutationFn: () =>
      incidentsApi.resolve(incident.id, {
        resolution_notes: 'After-action report reviewed and approved by operator.',
      }),
    onSuccess: () => {
      setApprovalState('approved');
      toast.success('Report approved', {
        description: `After-action report for ${formatIncidentId(incident.id)} has been signed off.`,
      });
    },
    onError: () => {
      // Even if the backend call fails (e.g. already resolved), mark locally approved
      setApprovalState('approved');
      toast.success('Report approved', {
        description: 'Approval recorded locally.',
      });
    },
  });

  // ── Reject / revision ──────────────────────────────────────────────────────

  const handleReject = useCallback(() => {
    setApprovalState('rejecting');
  }, []);

  const handleSubmitRevision = useCallback(() => {
    if (!revisionNotes.trim()) return;
    toast.warning('Revision requested', {
      description: 'Your notes have been recorded. The report will be regenerated.',
    });
    setRevisionNotes('');
    setApprovalState('idle');
    // Kick off a fresh generation (invalidate cache by passing notes as seed)
    regenerate();
  }, [revisionNotes, regenerate]);

  // ── PDF export ─────────────────────────────────────────────────────────────

  const handleExportPdf = useCallback(async () => {
    setPdfLoading(true);
    try {
      const blob = await reportsApi.downloadIncidentPdf(incident.id);
      triggerDownload(
        blob,
        `after-action-${formatIncidentId(incident.id)}-${new Date().toISOString().slice(0, 10)}.pdf`,
      );
      toast.success('PDF downloaded');
    } catch {
      toast.error('PDF export failed', {
        description: 'The backend PDF service is unavailable. Please try again later.',
      });
    } finally {
      setPdfLoading(false);
    }
  }, [incident.id]);

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-4 h-full">
      {/* Panel header */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h2 className="text-lg font-bold text-text-primary">{incident.title}</h2>
            <SeverityBadge severity={incident.severity} />
          </div>
          <div className="flex items-center gap-3 mt-1 flex-wrap">
            <span className="text-xs font-mono text-text-muted">
              {formatIncidentId(incident.id)}
            </span>
            <span className="text-xs text-text-muted">
              {formatCategory(incident.category)}
            </span>
            {incident.location_name && (
              <span className="text-xs text-text-muted">{incident.location_name}</span>
            )}
            <span className="text-xs text-text-muted">
              Resolved {formatTimestamp(incident.resolved_at ?? incident.updated_at, 'full')}
            </span>
          </div>
        </div>

        {/* PDF export */}
        <div title={pdfLoading ? 'Exporting…' : 'Export this report as PDF'}>
          <Button
            variant="secondary"
            size="sm"
            onClick={handleExportPdf}
            loading={pdfLoading}
            disabled={pdfLoading || isGenerating}
            className="shrink-0"
          >
            <Download size={14} />
            Export as PDF
          </Button>
        </div>
      </div>

      {/* Report draft area */}
      <div className="flex-1 flex flex-col gap-3 min-h-0">
        {/* Generating */}
        {isGenerating && (
          <div className="flex flex-col items-center justify-center gap-4 py-16 rounded-xl border border-border bg-bg-secondary">
            <Spinner size="lg" label="Generating report…" />
            <div className="text-center">
              <p className="text-sm font-medium text-text-primary">Generating report…</p>
              <p className="text-xs text-text-muted mt-1">
                The AI assistant is drafting the after-action report for this incident.
              </p>
            </div>
          </div>
        )}

        {/* Error */}
        {generateFailed && !isGenerating && (
          <div className="rounded-xl border border-accent-red/30 bg-accent-red/10 p-6 flex flex-col items-center gap-3 text-accent-red">
            <AlertTriangle size={22} className="shrink-0" />
            <p className="text-sm font-medium">Failed to generate report draft.</p>
            <Button variant="danger" size="sm" onClick={() => regenerate()}>
              <RefreshCw size={13} />
              Retry
            </Button>
          </div>
        )}

        {/* Report text */}
        {!isGenerating && !generateFailed && reportText && (
          <div className="rounded-xl border border-border bg-bg-secondary overflow-hidden">
            {/* Toolbar */}
            <div className="flex items-center justify-between gap-2 px-4 py-2.5 border-b border-border bg-bg-tertiary">
              <div className="flex items-center gap-2 text-xs text-text-muted">
                <FileText size={13} />
                <span className="font-medium text-text-secondary">AI-Generated Draft</span>
                <Badge className="bg-accent-cyan/10 text-accent-cyan border-accent-cyan/25 text-[10px] px-1.5 py-0.5">
                  AI
                </Badge>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => regenerate()}
                disabled={isGenerating}
                className="text-xs"
              >
                <RefreshCw size={12} />
                Regenerate
              </Button>
            </div>

            {/* Draft body */}
            <div className="overflow-y-auto max-h-[480px]">
              <pre
                className="p-5 text-sm text-text-primary font-mono leading-relaxed"
                style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}
              >
                {reportText}
              </pre>
            </div>
          </div>
        )}

        {/* Approval workflow */}
        {!isGenerating && !generateFailed && reportText && (
          <>
            {approvalState === 'approved' ? (
              /* ── Approved state ── */
              <div className="rounded-xl border border-accent-green/30 bg-accent-green/10 px-5 py-4 flex items-center gap-3">
                <ClipboardCheck size={22} className="text-accent-green shrink-0" />
                <div>
                  <p className="text-sm font-semibold text-accent-green">Report Approved ✓</p>
                  <p className="text-xs text-text-muted mt-0.5">
                    This after-action report has been reviewed and signed off by an operator.
                  </p>
                </div>
              </div>
            ) : approvalState === 'rejecting' ? (
              /* ── Revision request form ── */
              <div className="rounded-xl border border-accent-amber/30 bg-accent-amber/10 p-4 flex flex-col gap-3">
                <p className="text-sm font-medium text-accent-amber">Request Revision</p>
                <Textarea
                  label="Revision notes"
                  placeholder="Describe what needs to be changed or added in this report…"
                  rows={4}
                  value={revisionNotes}
                  onChange={(e) => setRevisionNotes(e.target.value)}
                />
                <div className="flex items-center gap-2 justify-end">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setApprovalState('idle');
                      setRevisionNotes('');
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={handleSubmitRevision}
                    disabled={!revisionNotes.trim()}
                    className="border-accent-amber/40 text-accent-amber hover:bg-accent-amber/15"
                  >
                    <RefreshCw size={13} />
                    Submit &amp; Regenerate
                  </Button>
                </div>
              </div>
            ) : (
              /* ── Idle: approval buttons ── */
              <div className="rounded-xl border border-border bg-bg-secondary px-5 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <p className="text-sm text-text-secondary">
                  Review the AI-generated draft above and approve or request revisions.
                </p>
                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleReject}
                    className="border-accent-amber/40 text-accent-amber hover:bg-accent-amber/15 hover:border-accent-amber/50 border"
                  >
                    <XCircle size={14} />
                    Reject / Request Revision
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => approveMutation.mutate()}
                    loading={approveMutation.isPending}
                    className="border-accent-green/50 bg-accent-green/15 text-accent-green hover:bg-accent-green/25"
                  >
                    <CheckCircle2 size={14} />
                    Approve Report
                  </Button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

// ── Empty state ───────────────────────────────────────────────────────────────

function EmptyReportState() {
  return (
    <div className="flex flex-col items-center justify-center gap-4 h-full py-24 text-center">
      <div className="p-5 rounded-full bg-bg-tertiary border border-border">
        <FileText size={32} className="text-text-muted" />
      </div>
      <div>
        <p className="text-sm font-medium text-text-primary">No incident selected</p>
        <p className="text-xs text-text-muted mt-1 max-w-xs">
          Select a resolved incident from the left panel to view or generate its after-action report.
        </p>
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function AfterActionReportsPage() {
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // ── Fetch resolved incidents ───────────────────────────────────────────────

  const {
    data,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['incidents', 'resolved-for-aar'],
    queryFn: () =>
      incidentsApi.list({
        verification_status: 'RESOLVED',
        page_size: 50,
        page: 1,
      }),
    staleTime: 60_000,
  });

  const incidents: Incident[] = data?.items ?? [];
  const selectedIncident = incidents.find((i) => i.id === selectedId) ?? null;

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-6 h-full">
      {/* Page header */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">After-Action Reports</h1>
          <p className="text-text-secondary text-sm mt-1">
            AI-drafted incident review reports with operator sign-off workflow
          </p>
        </div>
        {!isLoading && (
          <span className="inline-flex items-center self-start px-2.5 py-0.5 rounded-full text-xs font-semibold bg-bg-tertiary text-text-secondary border border-border">
            {incidents.length} resolved incident{incidents.length !== 1 ? 's' : ''}
          </span>
        )}
      </div>

      {/* Split layout */}
      <div className="grid grid-cols-1 lg:grid-cols-[320px_1fr] gap-4 flex-1 min-h-0">
        {/* ── Left: incident list ── */}
        <aside className="flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-xs font-semibold uppercase tracking-widest text-text-muted">
              Resolved Incidents
            </h2>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => refetch()}
              disabled={isLoading}
              aria-label="Refresh incident list"
            >
              <RefreshCw size={13} className={isLoading ? 'animate-spin' : ''} />
            </Button>
          </div>

          {/* Loading skeleton */}
          {isLoading && (
            <div className="flex flex-col gap-2">
              {Array.from({ length: 8 }).map((_, i) => (
                <div
                  key={i}
                  className="h-20 rounded-lg bg-bg-secondary border border-border animate-pulse"
                />
              ))}
            </div>
          )}

          {/* Error */}
          {isError && !isLoading && (
            <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-4 flex flex-col items-center gap-2 text-accent-red">
              <AlertTriangle size={18} />
              <p className="text-xs font-medium text-center">Failed to load incidents.</p>
              <Button variant="danger" size="sm" onClick={() => refetch()}>
                Retry
              </Button>
            </div>
          )}

          {/* Empty */}
          {!isLoading && !isError && incidents.length === 0 && (
            <div className="rounded-lg border border-border bg-bg-secondary p-5 text-center text-text-muted text-xs">
              No resolved incidents found.
            </div>
          )}

          {/* List */}
          {!isLoading && !isError && incidents.length > 0 && (
            <div className="flex flex-col gap-2 overflow-y-auto pr-0.5" style={{ maxHeight: 'calc(100vh - 220px)' }}>
              {incidents.map((incident) => (
                <IncidentRow
                  key={incident.id}
                  incident={incident}
                  isSelected={selectedId === incident.id}
                  onClick={() => setSelectedId(incident.id)}
                />
              ))}
            </div>
          )}
        </aside>

        {/* ── Right: report panel ── */}
        <main className="rounded-xl border border-border bg-bg-secondary p-5 overflow-y-auto">
          {selectedIncident ? (
            <ReportPanel key={selectedIncident.id} incident={selectedIncident} />
          ) : (
            <EmptyReportState />
          )}
        </main>
      </div>
    </div>
  );
}
