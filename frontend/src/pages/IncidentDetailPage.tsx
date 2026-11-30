/**
 * IncidentDetailPage
 *
 * Full incident detail view with:
 *  1. Header — ID, title, severity/status/verification badges, action buttons
 *  2. Overview grid — metadata, evidence snapshot, detection explanation
 *  3. Verification workflow — Confirm / False Positive buttons when PENDING
 *  4. Assign operator panel
 *  5. Notes timeline
 *  6. Alert delivery history table
 *  7. Response actions list + "Record Action" modal for escalated incidents
 */

import React, { useState, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  UserPlus,
  CheckCheck,
  MessageSquarePlus,
  Camera,
  MapPin,
  Clock,
  Info,
  Boxes,
  ShieldAlert,
  User,
  FileWarning,
} from 'lucide-react';

import { Button }                       from '../components/ui/Button';
import { Card, CardHeader, CardBody }   from '../components/ui/Card';
import { Modal }                        from '../components/ui/Modal';
import { Textarea }                     from '../components/ui/Textarea';
import { Select }                       from '../components/ui/Select';
import { SeverityBadge, StatusBadge }   from '../components/ui/Badge';
import { Spinner }                      from '../components/ui/Spinner';
import { Table }                        from '../components/ui/Table';
import { toast }                        from '../components/ui/Toast';

import { incidentsApi }   from '../services/incidentsApi';
import { adminApi }       from '../services/adminApi';
import { emergencyApi }   from '../services/emergencyApi';
import { notificationsApi } from '../services/notificationsApi';

import { getSeverityColor, getSeverityTextClass, getSeverityBgClass } from '../utils/severity';

import type {
  IncidentDetail,
  VerificationStatus,
  Notification,
  EmergencyActionType,
  User as UserType,
} from '../types';

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
}

function initialsOf(name?: string | null): string {
  if (!name) return '?';
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('');
}

/** Derives a stable background colour from initials for the avatar. */
function avatarBgClass(name?: string | null): string {
  const palette = [
    'bg-accent-green/20 text-accent-green',
    'bg-accent-cyan/20 text-accent-cyan',
    'bg-accent-amber/20 text-accent-amber',
    'bg-[rgba(107,124,255,0.2)] text-[#6b7cff]',
    'bg-[rgba(255,107,53,0.2)] text-[#ff6b35]',
  ];
  if (!name) return palette[0];
  const index = name.charCodeAt(0) % palette.length;
  return palette[index];
}

// ─── Confidence bar ───────────────────────────────────────────────────────────

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const color =
    pct >= 80 ? 'bg-accent-green' :
    pct >= 50 ? 'bg-accent-amber' :
                'bg-accent-red';

  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 rounded-full bg-bg-hover overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs font-mono text-text-secondary w-9 text-right">{pct}%</span>
    </div>
  );
}

// ─── Meta row ─────────────────────────────────────────────────────────────────

function MetaRow({
  icon,
  label,
  children,
}: {
  icon: React.ReactNode;
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-start gap-2 py-1.5">
      <span className="text-text-muted mt-0.5 shrink-0">{icon}</span>
      <span className="text-xs text-text-muted uppercase tracking-wider min-w-[110px] shrink-0">
        {label}
      </span>
      <span className="text-sm text-text-primary">{children}</span>
    </div>
  );
}

// ─── Section heading ──────────────────────────────────────────────────────────

function SectionHeading({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="text-xs font-semibold uppercase tracking-widest text-text-muted mb-3">
      {children}
    </h2>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function IncidentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  // ── local UI state
  const [noteContent, setNoteContent] = useState('');
  const [selectedOperatorId, setSelectedOperatorId] = useState('');
  const [showActionModal, setShowActionModal] = useState(false);
  const [actionType, setActionType] = useState<EmergencyActionType | ''>('');
  const [actionNotes, setActionNotes] = useState('');

  const noteRef = useRef<HTMLTextAreaElement>(null);

  // ── data queries
  const incidentQuery = useQuery({
    queryKey: ['incident', id],
    queryFn: () => incidentsApi.get(id!),
    enabled: !!id,
    staleTime: 15_000,
  });

  const usersQuery = useQuery({
    queryKey: ['admin-users'],
    queryFn: () => adminApi.listUsers(),
    staleTime: 60_000,
  });

  const notificationsQuery = useQuery({
    queryKey: ['notifications', id],
    queryFn: () => notificationsApi.list({ incident_id: id, page_size: 50 }),
    enabled: !!id,
    staleTime: 15_000,
  });

  const actionsQuery = useQuery({
    queryKey: ['emergency-actions', id],
    queryFn: () => emergencyApi.getActions(id!),
    enabled: !!id,
    staleTime: 15_000,
  });

  const incident = incidentQuery.data as IncidentDetail | undefined;

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['incident', id] });
    queryClient.invalidateQueries({ queryKey: ['emergency-actions', id] });
    queryClient.invalidateQueries({ queryKey: ['notifications', id] });
  };

  // ── mutations
  const verifyMutation = useMutation({
    mutationFn: ({ status, notes }: { status: VerificationStatus; notes?: string }) =>
      incidentsApi.verify(id!, { verification_status: status, notes }),
    onSuccess: () => {
      invalidate();
      toast.success('Incident verification updated');
    },
    onError: () => toast.error('Failed to update verification'),
  });

  const assignMutation = useMutation({
    mutationFn: (operatorId: string) =>
      incidentsApi.assign(id!, { assigned_to: operatorId }),
    onSuccess: () => {
      invalidate();
      toast.success('Operator assigned');
    },
    onError: () => toast.error('Failed to assign operator'),
  });

  const escalateMutation = useMutation({
    mutationFn: () => incidentsApi.escalate(id!, {}),
    onSuccess: () => {
      invalidate();
      toast.success('Incident escalated');
    },
    onError: () => toast.error('Failed to escalate incident'),
  });

  const resolveMutation = useMutation({
    mutationFn: () =>
      incidentsApi.resolve(id!, { resolution_notes: 'Resolved via detail view' }),
    onSuccess: () => {
      invalidate();
      toast.success('Incident resolved');
    },
    onError: () => toast.error('Failed to resolve incident'),
  });

  const noteMutation = useMutation({
    mutationFn: (content: string) => incidentsApi.addNote(id!, { content }),
    onSuccess: () => {
      invalidate();
      setNoteContent('');
      toast.success('Note added');
    },
    onError: () => toast.error('Failed to add note'),
  });

  const recordActionMutation = useMutation({
    mutationFn: () =>
      emergencyApi.recordAction({
        incident_id: id!,
        action_type: actionType as EmergencyActionType,
        description: actionNotes,
        confirmed: true,
      }),
    onSuccess: () => {
      invalidate();
      setShowActionModal(false);
      setActionType('');
      setActionNotes('');
      toast.success('Response action recorded');
    },
    onError: () => toast.error('Failed to record action'),
  });

  // ── loading / error states
  if (incidentQuery.isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Spinner size="lg" />
      </div>
    );
  }

  if (incidentQuery.isError || !incident) {
    return (
      <div className="flex flex-col items-center justify-center h-64 gap-3 text-text-secondary">
        <FileWarning size={40} className="text-accent-red opacity-70" />
        <p className="text-sm">Incident not found or failed to load.</p>
        <Button variant="ghost" size="sm" onClick={() => navigate(-1)}>
          Go back
        </Button>
      </div>
    );
  }

  const isPending = incident.verification_status === 'PENDING';
  const isEscalated =
    (incident as unknown as Record<string, unknown>).status === 'ESCALATED' ||
    incident.severity === 'CRITICAL';

  const operators: UserType[] = usersQuery.data?.users ?? [];

  // ─────────────────────────────────────────────────────────────────────────────
  // Section 1 — Header
  // ─────────────────────────────────────────────────────────────────────────────

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-6">

      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex flex-col gap-2">
          <button
            onClick={() => navigate(-1)}
            className="inline-flex items-center gap-1 text-sm text-text-muted hover:text-text-primary transition-colors w-fit"
          >
            <ArrowLeft size={14} />
            Incidents
          </button>

          <div className="flex flex-wrap items-center gap-2">
            <code className="text-xs font-mono text-text-muted bg-bg-tertiary border border-border px-2 py-0.5 rounded">
              {incident.id}
            </code>
            <SeverityBadge severity={incident.severity} />
            <StatusBadge status={incident.verification_status} />
            {incident.is_demo && (
              <span className="text-xs px-2 py-0.5 rounded border border-accent-amber/40 bg-accent-amber/10 text-accent-amber font-medium">
                DEMO
              </span>
            )}
          </div>

          <h1 className="text-xl font-semibold text-text-primary leading-snug">
            {incident.title}
          </h1>
        </div>

        {/* Action buttons */}
        <div className="flex flex-wrap items-center gap-2 sm:shrink-0">
          {isPending && (
            <>
              <Button
                variant="primary"
                size="sm"
                loading={verifyMutation.isPending && (verifyMutation.variables as { status: string })?.status === 'CONFIRMED'}
                onClick={() => verifyMutation.mutate({ status: 'CONFIRMED' as VerificationStatus })}
              >
                <CheckCircle2 size={14} />
                Verify
              </Button>
              <Button
                variant="danger"
                size="sm"
                loading={verifyMutation.isPending && (verifyMutation.variables as { status: string })?.status === 'FALSE_POSITIVE'}
                onClick={() => verifyMutation.mutate({ status: 'FALSE_POSITIVE' as VerificationStatus })}
              >
                <XCircle size={14} />
                Reject
              </Button>
            </>
          )}
          <Button
            variant="secondary"
            size="sm"
            loading={escalateMutation.isPending}
            onClick={() => escalateMutation.mutate()}
          >
            <AlertTriangle size={14} />
            Escalate
          </Button>
          <Button
            variant="ghost"
            size="sm"
            loading={resolveMutation.isPending}
            onClick={() => resolveMutation.mutate()}
          >
            <CheckCheck size={14} />
            Resolve
          </Button>
        </div>
      </div>

      {/* ─── Section 2 — Overview grid ─────────────────────────────────────────── */}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Left column — metadata */}
        <Card padding="md">
          <CardHeader>
            <span className="text-sm font-semibold text-text-primary flex items-center gap-2">
              <ShieldAlert size={15} className="text-text-muted" />
              Incident Overview
            </span>
          </CardHeader>
          <CardBody>
            <div className="divide-y divide-border/40">
              <MetaRow icon={<Info size={13} />} label="Incident ID">
                <code className="font-mono text-xs text-accent-cyan">{incident.id}</code>
              </MetaRow>

              <MetaRow icon={<Boxes size={13} />} label="Category">
                {incident.category.replace(/_/g, ' ')}
              </MetaRow>

              <MetaRow icon={<AlertTriangle size={13} />} label="Severity">
                <span className={`font-semibold ${getSeverityTextClass(incident.severity)}`}>
                  {incident.severity}
                </span>
              </MetaRow>

              {incident.detection_confidence != null && (
                <div className="py-1.5">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-text-muted shrink-0">
                      <Info size={13} />
                    </span>
                    <span className="text-xs text-text-muted uppercase tracking-wider min-w-[110px]">
                      Confidence
                    </span>
                  </div>
                  <div className="pl-6">
                    <ConfidenceBar value={incident.detection_confidence} />
                  </div>
                </div>
              )}

              {incident.camera_name && (
                <MetaRow icon={<Camera size={13} />} label="Camera">
                  {incident.camera_name}
                </MetaRow>
              )}

              {incident.location_name && (
                <MetaRow icon={<MapPin size={13} />} label="Location">
                  {incident.location_name}
                </MetaRow>
              )}

              <MetaRow icon={<Clock size={13} />} label="Created">
                {formatDate(incident.created_at)}
              </MetaRow>

              <MetaRow icon={<Clock size={13} />} label="Updated">
                {formatDate(incident.updated_at)}
              </MetaRow>

              {incident.assigned_name && (
                <MetaRow icon={<User size={13} />} label="Assigned To">
                  {incident.assigned_name}
                </MetaRow>
              )}

              {incident.description && (
                <div className="py-2">
                  <p className="text-xs text-text-muted uppercase tracking-wider mb-1">
                    Description
                  </p>
                  <p className="text-sm text-text-secondary leading-relaxed">
                    {incident.description}
                  </p>
                </div>
              )}

              {incident.is_demo && (
                <div className="py-2 mt-1 rounded-md border border-accent-amber/30 bg-accent-amber/5 px-3">
                  <p className="text-xs text-accent-amber font-medium">
                    ⚡ This is a simulated demo incident generated for training or testing purposes.
                  </p>
                </div>
              )}
            </div>
          </CardBody>
        </Card>

        {/* Right column — evidence + detection */}
        <div className="flex flex-col gap-5">

          {/* Evidence snapshot */}
          <Card padding="md">
            <CardHeader>
              <span className="text-sm font-semibold text-text-primary flex items-center gap-2">
                <Camera size={15} className="text-text-muted" />
                Evidence Snapshot
              </span>
            </CardHeader>
            <CardBody>
              {incident.evidence_snapshot_path ? (
                <img
                  src={incident.evidence_snapshot_path}
                  alt="Evidence snapshot"
                  className="w-full rounded-lg border-2 border-border object-cover max-h-64"
                  onError={(e) => {
                    (e.target as HTMLImageElement).style.display = 'none';
                  }}
                />
              ) : (
                <div className="flex flex-col items-center justify-center h-40 rounded-lg border border-dashed border-border bg-bg-secondary text-text-muted gap-2">
                  <Camera size={28} className="opacity-30" />
                  <span className="text-xs">No evidence captured</span>
                </div>
              )}
            </CardBody>
          </Card>

          {/* Detection explanation */}
          {incident.detection_data && (
            <Card padding="md">
              <CardHeader>
                <span className="text-sm font-semibold text-text-primary flex items-center gap-2">
                  <Info size={15} className="text-text-muted" />
                  Detection Details
                </span>
              </CardHeader>
              <CardBody>
                <div className="space-y-2 text-sm">
                  {!!(incident.detection_data as Record<string, unknown>).detection_type && (
                    <div className="flex items-center justify-between">
                      <span className="text-text-muted text-xs uppercase tracking-wider">Type</span>
                      <span className="text-text-primary font-medium">
                        {String((incident.detection_data as Record<string, unknown>).detection_type).replace(/_/g, ' ')}
                      </span>
                    </div>
                  )}

                  {(incident.detection_data as Record<string, unknown>).confidence != null && (
                    <div className="flex items-center justify-between">
                      <span className="text-text-muted text-xs uppercase tracking-wider">Confidence</span>
                      <span className="text-text-primary font-mono text-xs">
                        {Math.round(Number((incident.detection_data as Record<string, unknown>).confidence) * 100)}%
                      </span>
                    </div>
                  )}

                  {!!(incident.detection_data as Record<string, unknown>).bounding_box && (
                    <div>
                      <span className="text-text-muted text-xs uppercase tracking-wider block mb-1">Bounding Box</span>
                      <pre className="text-xs text-text-secondary bg-bg-secondary rounded p-2 overflow-x-auto scrollbar-vydrax">
                        {JSON.stringify((incident.detection_data as Record<string, unknown>).bounding_box, null, 2)}
                      </pre>
                    </div>
                  )}

                  {!!(incident.detection_data as Record<string, unknown>).model_name && (
                    <div className="flex items-center justify-between">
                      <span className="text-text-muted text-xs uppercase tracking-wider">Model</span>
                      <span className="text-text-secondary text-xs font-mono">
                        {String((incident.detection_data as Record<string, unknown>).model_name)}
                      </span>
                    </div>
                  )}
                </div>
              </CardBody>
            </Card>
          )}
        </div>
      </div>

      {/* ─── Section 3 — Verification workflow ────────────────────────────────── */}

      {incident.verification_status === 'PENDING' && (
        <Card padding="md">
          <SectionHeading>Verification Workflow</SectionHeading>
          <div className="flex flex-wrap gap-3">
            <Button
              variant="primary"
              size="md"
              loading={verifyMutation.isPending && (verifyMutation.variables as { status: string })?.status === 'CONFIRMED'}
              onClick={() => verifyMutation.mutate({ status: 'CONFIRMED' as VerificationStatus })}
            >
              <CheckCircle2 size={15} />
              Confirm Incident
            </Button>
            <Button
              variant="danger"
              size="md"
              loading={verifyMutation.isPending && (verifyMutation.variables as { status: string })?.status === 'FALSE_POSITIVE'}
              onClick={() => verifyMutation.mutate({ status: 'FALSE_POSITIVE' as VerificationStatus })}
            >
              <XCircle size={15} />
              Mark False Positive
            </Button>
          </div>
          <p className="mt-3 text-xs text-text-muted">
            This incident is awaiting human verification. Confirm it to trigger response workflows, or reject it as a false positive.
          </p>
        </Card>
      )}

      {/* ─── Section 4 — Assign operator ──────────────────────────────────────── */}

      <Card padding="md">
        <SectionHeading>Assign Operator</SectionHeading>
        <div className="flex items-start gap-3">
          <div className="flex items-center gap-2 mr-auto">
            <User size={15} className="text-text-muted shrink-0" />
            <span className="text-sm text-text-secondary">
              {incident.assigned_name ?? (
                <span className="italic text-text-muted">Unassigned</span>
              )}
            </span>
          </div>
        </div>
        <div className="flex items-end gap-3 mt-4">
          <div className="flex-1 max-w-xs">
            <Select
              label="Select Operator"
              value={selectedOperatorId}
              onChange={(e) => setSelectedOperatorId(e.target.value)}
              disabled={usersQuery.isLoading}
            >
              <option value="">— choose an operator —</option>
              {operators.map((u) => (
                <option key={u.id} value={String(u.id)}>
                  {u.full_name ?? u.username} ({u.email})
                </option>
              ))}
            </Select>
          </div>
          <Button
            variant="secondary"
            size="md"
            loading={assignMutation.isPending}
            disabled={!selectedOperatorId}
            onClick={() => assignMutation.mutate(selectedOperatorId)}
          >
            <UserPlus size={14} />
            Assign
          </Button>
        </div>
      </Card>

      {/* ─── Section 5 — Notes timeline ───────────────────────────────────────── */}

      <Card padding="md">
        <SectionHeading>Notes Timeline</SectionHeading>

        {/* Existing notes */}
        {incident.notes.length === 0 ? (
          <p className="text-sm text-text-muted italic mb-4">No notes yet.</p>
        ) : (
          <ul className="space-y-3 mb-5">
            {incident.notes.map((note) => (
              <li key={note.id} className="flex gap-3">
                <div
                  className={`h-8 w-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${avatarBgClass(note.author_name)}`}
                >
                  {initialsOf(note.author_name)}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-0.5">
                    <span className="text-sm font-medium text-text-primary">
                      {note.author_name ?? 'Unknown'}
                    </span>
                    <span className="text-xs text-text-muted">{formatDate(note.created_at)}</span>
                  </div>
                  <p className="text-sm text-text-secondary whitespace-pre-wrap">{note.content}</p>
                </div>
              </li>
            ))}
          </ul>
        )}

        {/* Add note */}
        <div className="border-t border-border pt-4 space-y-3">
          <Textarea
            ref={noteRef}
            label="Add Note"
            placeholder="Enter a note about this incident…"
            value={noteContent}
            onChange={(e) => setNoteContent(e.target.value)}
            rows={3}
          />
          <div className="flex justify-end">
            <Button
              variant="primary"
              size="sm"
              loading={noteMutation.isPending}
              disabled={!noteContent.trim()}
              onClick={() => noteMutation.mutate(noteContent.trim())}
            >
              <MessageSquarePlus size={14} />
              Add Note
            </Button>
          </div>
        </div>
      </Card>

      {/* ─── Section 6 — Alert delivery history ───────────────────────────────── */}

      <Card padding="md">
        <SectionHeading>Alert Delivery History</SectionHeading>
        {notificationsQuery.isLoading ? (
          <div className="flex justify-center py-8">
            <Spinner size="sm" />
          </div>
        ) : (
          <Table<Notification>
            rowKey={(row) => row.id}
            columns={[
              {
                key: 'channel',
                header: 'Channel',
                render: (row) => (
                  <span className="text-xs font-mono uppercase text-text-secondary">
                    {row.channel}
                  </span>
                ),
              },
              {
                key: 'status',
                header: 'Status',
                render: (row) => <StatusBadge status={row.status} />,
              },
              {
                key: 'sent_at',
                header: 'Sent At',
                render: (row) => (
                  <span className="text-xs text-text-secondary">{formatDate(row.sent_at)}</span>
                ),
              },
              {
                key: 'acknowledged_at',
                header: 'Acknowledged At',
                render: (row) => (
                  <span className="text-xs text-text-secondary">{formatDate(row.acknowledged_at)}</span>
                ),
              },
            ]}
            data={notificationsQuery.data?.items ?? []}
            emptyState={
              <span className="text-text-muted text-xs italic">No alerts have been delivered for this incident.</span>
            }
          />
        )}
      </Card>

      {/* ─── Section 7 — Response actions ─────────────────────────────────────── */}

      <Card padding="md">
        <div className="flex items-center justify-between mb-3">
          <SectionHeading>Response Actions</SectionHeading>
          {isEscalated && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setShowActionModal(true)}
            >
              <MessageSquarePlus size={13} />
              Record Response Action
            </Button>
          )}
        </div>

        {actionsQuery.isLoading ? (
          <div className="flex justify-center py-8">
            <Spinner size="sm" />
          </div>
        ) : (incident.response_actions ?? []).length === 0 ? (
          <p className="text-sm text-text-muted italic">No response actions recorded.</p>
        ) : (
          <ul className="space-y-3">
            {(incident.response_actions ?? []).map((action) => (
              <li
                key={action.id}
                className="flex items-start gap-3 p-3 rounded-lg bg-bg-secondary border border-border"
              >
                <div className="h-8 w-8 rounded-full bg-accent-cyan/15 text-accent-cyan flex items-center justify-center shrink-0">
                  <ShieldAlert size={14} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2 mb-0.5">
                    <span className="text-sm font-medium text-text-primary uppercase tracking-wide">
                      {action.action_type.replace(/_/g, ' ')}
                    </span>
                    <StatusBadge status={action.status} />
                    {action.operator_name && (
                      <span className="text-xs text-text-muted">by {action.operator_name}</span>
                    )}
                    <span className="text-xs text-text-muted ml-auto">{formatDate(action.created_at)}</span>
                  </div>
                  {action.description && (
                    <p className="text-sm text-text-secondary">{action.description}</p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {/* ─── Record Response Action modal ─────────────────────────────────────── */}

      <Modal
        open={showActionModal}
        onClose={() => setShowActionModal(false)}
        title="Record Response Action"
        description="Document an action taken in response to this incident."
        size="md"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowActionModal(false)}
              disabled={recordActionMutation.isPending}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={recordActionMutation.isPending}
              disabled={!actionType}
              onClick={() => recordActionMutation.mutate()}
            >
              Record Action
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <Select
            label="Action Type"
            value={actionType}
            onChange={(e) => setActionType(e.target.value as EmergencyActionType)}
          >
            <option value="">— select action type —</option>
            <option value="CALL">Call</option>
            <option value="SMS">SMS</option>
            <option value="EMAIL">Email</option>
            <option value="ESCALATE">Escalate</option>
            <option value="DISPATCH_SECURITY">Dispatch Security</option>
            <option value="CALL_EMS">Call EMS</option>
            <option value="ALARM">Trigger Alarm</option>
          </Select>

          <Textarea
            label="Notes"
            placeholder="Describe the action taken…"
            value={actionNotes}
            onChange={(e) => setActionNotes(e.target.value)}
            rows={4}
          />
        </div>
      </Modal>
    </div>
  );
}
