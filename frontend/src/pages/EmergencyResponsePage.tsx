/**
 * EmergencyResponsePage
 *
 * Four sections:
 *  1. Emergency contacts CRUD table (Add / Edit / Delete with confirmation)
 *  2. Active escalated incidents panel
 *  3. Emergency action panel (contact + action type, requires explicit confirmation)
 *  4. Response action history for the selected incident
 *
 * Requirements: R8.1–R8.6 — no real external communications; every real-world
 * action requires explicit operator confirmation before the API call is made.
 */

import { useState, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Phone,
  Plus,
  Pencil,
  Trash2,
  AlertTriangle,
  Zap,
  X,
  Clock,
  User,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Select } from '../components/ui/Select';
import { Textarea } from '../components/ui/Textarea';
import { Badge, SeverityBadge, StatusBadge } from '../components/ui/Badge';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { Table } from '../components/ui/Table';
import type { TableColumn } from '../components/ui/Table';
import { Spinner } from '../components/ui/Spinner';
import { toast } from '../components/ui/Toast';

import { emergencyApi } from '../services/emergencyApi';
import { incidentsApi } from '../services/incidentsApi';

import {
  EmergencyServiceType,
  EmergencyActionType,
} from '../types';
import type {
  EmergencyContact,
  EmergencyContactCreate,
  EmergencyContactUpdate,
  Incident,
  IncidentDetail,
  ResponseAction,
} from '../types';

// ── Constants ─────────────────────────────────────────────────────────────────

// (EmergencyServiceType and EmergencyActionType are imported as values above)

const SERVICE_TYPE_OPTIONS: { value: EmergencyServiceType; label: string }[] = [
  { value: EmergencyServiceType.POLICE, label: 'Police' },
  { value: EmergencyServiceType.AMBULANCE, label: 'Ambulance' },
  { value: EmergencyServiceType.FIRE, label: 'Fire' },
  { value: EmergencyServiceType.GENERAL_EMERGENCY, label: 'General Emergency' },
  { value: EmergencyServiceType.ORGANISATION, label: 'Organisation' },
  { value: EmergencyServiceType.CARETAKER, label: 'Caretaker' },
];

const ACTION_TYPE_OPTIONS: { value: EmergencyActionType; label: string; description: string }[] = [
  { value: EmergencyActionType.CALL, label: 'Call', description: 'Place a phone call to the contact' },
  { value: EmergencyActionType.SMS, label: 'Send SMS', description: 'Send a text message to the contact' },
  { value: EmergencyActionType.EMAIL, label: 'Send Email', description: 'Send an email to the contact' },
  { value: EmergencyActionType.ESCALATE, label: 'Escalate', description: 'Escalate the incident to a higher authority' },
  { value: EmergencyActionType.DISPATCH_SECURITY, label: 'Dispatch Security', description: 'Dispatch on-site security personnel' },
  { value: EmergencyActionType.CALL_EMS, label: 'Call EMS', description: 'Request emergency medical services' },
  { value: EmergencyActionType.ALARM, label: 'Trigger Alarm', description: 'Activate on-site alarm system' },
];

// ── Helpers ───────────────────────────────────────────────────────────────────

function serviceTypeLabel(type: string): string {
  return SERVICE_TYPE_OPTIONS.find((o) => o.value === type)?.label ?? type;
}

function formatTs(ts: string): string {
  try {
    return new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    }).format(new Date(ts));
  } catch {
    return ts;
  }
}

// ── Empty contact form ────────────────────────────────────────────────────────

function emptyContactForm(): EmergencyContactCreate {
  return {
    name: '',
    role: '',
    phone: '',
    email: '',
    service_type: EmergencyServiceType.GENERAL_EMERGENCY,
    priority: 1,
    notes: '',
    is_active: true,
  };
}

// ── Contact Form Modal ─────────────────────────────────────────────────────────

interface ContactFormModalProps {
  open: boolean;
  onClose: () => void;
  initial?: EmergencyContact | null;
  onSaved: () => void;
}

function ContactFormModal({ open, onClose, initial, onSaved }: ContactFormModalProps) {
  const isEditing = !!initial;

  const [form, setForm] = useState<EmergencyContactCreate>(() =>
    initial
      ? {
          name: initial.name,
          role: initial.role ?? '',
          phone: initial.phone,
          email: initial.email ?? '',
          service_type: initial.service_type,
          priority: initial.priority,
          notes: initial.notes ?? '',
          is_active: initial.is_active,
        }
      : emptyContactForm(),
  );
  const [errors, setErrors] = useState<Partial<Record<keyof EmergencyContactCreate, string>>>({});

  // Reset form when modal opens with new data
  const handleOpen = useCallback(() => {
    setForm(
      initial
        ? {
            name: initial.name,
            role: initial.role ?? '',
            phone: initial.phone,
            email: initial.email ?? '',
            service_type: initial.service_type,
            priority: initial.priority,
            notes: initial.notes ?? '',
            is_active: initial.is_active,
          }
        : emptyContactForm(),
    );
    setErrors({});
  }, [initial]);

  // Fire on mount/remount (open changes)
  useState(() => { if (open) handleOpen(); });

  const createMutation = useMutation({
    mutationFn: (data: EmergencyContactCreate) => emergencyApi.createContact(data),
    onSuccess: () => {
      toast.success(isEditing ? 'Contact updated.' : 'Contact added.');
      onSaved();
      onClose();
    },
    onError: () => toast.error('Failed to save contact.'),
  });

  const updateMutation = useMutation({
    mutationFn: (data: EmergencyContactUpdate) =>
      emergencyApi.updateContact(initial!.id, data),
    onSuccess: () => {
      toast.success('Contact updated.');
      onSaved();
      onClose();
    },
    onError: () => toast.error('Failed to update contact.'),
  });

  function validate(): boolean {
    const e: typeof errors = {};
    if (!form.name.trim()) e.name = 'Name is required.';
    if (!form.phone.trim()) e.phone = 'Phone is required.';
    const prio = form.priority ?? 1;
    if (prio < 1 || prio > 10) e.priority = 'Priority must be 1–10.';
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  function handleSubmit() {
    if (!validate()) return;
    if (isEditing) {
      updateMutation.mutate(form as EmergencyContactUpdate);
    } else {
      createMutation.mutate(form);
    }
  }

  const saving = createMutation.isPending || updateMutation.isPending;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={isEditing ? 'Edit Emergency Contact' : 'Add Emergency Contact'}
      size="md"
      disableBackdropClose={saving}
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button variant="primary" size="sm" onClick={handleSubmit} loading={saving}>
            {isEditing ? 'Save Changes' : 'Add Contact'}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <Input
            label="Full Name"
            value={form.name}
            onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
            error={errors.name}
            placeholder="e.g. City Police Control"
          />
          <Input
            label="Role / Title"
            value={form.role ?? ''}
            onChange={(e) => setForm((f) => ({ ...f, role: e.target.value }))}
            placeholder="e.g. Duty Officer"
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Input
            label="Phone"
            type="tel"
            value={form.phone}
            onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))}
            error={errors.phone}
            placeholder="e.g. 112"
          />
          <Input
            label="Email (optional)"
            type="email"
            value={form.email ?? ''}
            onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
            placeholder="contact@example.com"
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Select
            label="Service Type"
            value={form.service_type}
            onChange={(e) =>
              setForm((f) => ({ ...f, service_type: e.target.value as EmergencyServiceType }))
            }
          >
            {SERVICE_TYPE_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>

          <Input
            label="Priority (1 = highest)"
            type="number"
            min={1}
            max={10}
            value={form.priority}
            onChange={(e) =>
              setForm((f) => ({ ...f, priority: parseInt(e.target.value, 10) || 1 }))
            }
            error={errors.priority}
          />
        </div>

        <Textarea
          label="Notes (optional)"
          value={form.notes ?? ''}
          onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
          placeholder="Additional instructions or context…"
          rows={3}
        />

        <div className="flex items-center gap-2">
          <input
            id="contact-active"
            type="checkbox"
            className="rounded border-border bg-bg-secondary text-accent-green focus:ring-accent-green/40 h-4 w-4"
            checked={form.is_active ?? true}
            onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.checked }))}
          />
          <label htmlFor="contact-active" className="text-sm text-text-secondary select-none">
            Active (visible in emergency panel)
          </label>
        </div>
      </div>
    </Modal>
  );
}

// ── Delete Confirmation Dialog ─────────────────────────────────────────────────

interface DeleteContactDialogProps {
  contact: EmergencyContact | null;
  onClose: () => void;
  onDeleted: () => void;
}

function DeleteContactDialog({ contact, onClose, onDeleted }: DeleteContactDialogProps) {
  const deleteMutation = useMutation({
    mutationFn: () => emergencyApi.deleteContact(contact!.id),
    onSuccess: () => {
      toast.success('Contact removed.');
      onDeleted();
      onClose();
    },
    onError: () => toast.error('Failed to delete contact.'),
  });

  return (
    <Modal
      open={!!contact}
      onClose={onClose}
      title="Delete Emergency Contact"
      size="sm"
      disableBackdropClose={deleteMutation.isPending}
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={onClose} disabled={deleteMutation.isPending}>
            Cancel
          </Button>
          <Button
            variant="danger"
            size="sm"
            onClick={() => deleteMutation.mutate()}
            loading={deleteMutation.isPending}
          >
            Delete
          </Button>
        </>
      }
    >
      <p className="text-sm text-text-secondary">
        Remove{' '}
        <span className="font-semibold text-text-primary">{contact?.name}</span> from the
        emergency contacts list? This cannot be undone.
      </p>
    </Modal>
  );
}

// ── Emergency Action Modal ─────────────────────────────────────────────────────

interface EmergencyActionModalProps {
  incident: Incident | null;
  contacts: EmergencyContact[];
  onClose: () => void;
  onActionRecorded: () => void;
}

function EmergencyActionModal({
  incident,
  contacts,
  onClose,
  onActionRecorded,
}: EmergencyActionModalProps) {
  const [contactId, setContactId] = useState('');
  const [actionType, setActionType] = useState<EmergencyActionType>(EmergencyActionType.CALL);
  const [description, setDescription] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [validationError, setValidationError] = useState('');

  const actionInfo = ACTION_TYPE_OPTIONS.find((a) => a.value === actionType);

  const recordMutation = useMutation({
    mutationFn: () =>
      emergencyApi.recordAction({
        incident_id: incident!.id,
        contact_id: contactId || undefined,
        action_type: actionType,
        description: description || undefined,
        confirmed: true,
      }),
    onSuccess: () => {
      toast.success('Emergency action recorded.');
      onActionRecorded();
      onClose();
    },
    onError: () => toast.error('Failed to record action.'),
  });

  function handleClose() {
    setContactId('');
    setActionType(EmergencyActionType.CALL);
    setDescription('');
    setConfirmed(false);
    setValidationError('');
    onClose();
  }

  function handleSubmit() {
    if (!confirmed) {
      setValidationError('You must confirm this action before proceeding.');
      return;
    }
    setValidationError('');
    recordMutation.mutate();
  }

  if (!incident) return null;

  return (
    <Modal
      open={!!incident}
      onClose={handleClose}
      title="Record Emergency Action"
      description={`Incident: ${incident.id} — ${incident.title}`}
      size="md"
      disableBackdropClose={recordMutation.isPending}
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={handleClose} disabled={recordMutation.isPending}>
            Cancel
          </Button>
          <Button
            variant="danger"
            size="sm"
            onClick={handleSubmit}
            loading={recordMutation.isPending}
            disabled={!confirmed}
          >
            Record Action
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {/* Warning banner */}
        <div className="flex items-start gap-2 rounded-lg border border-accent-amber/30 bg-accent-amber/10 p-3">
          <AlertTriangle size={16} className="shrink-0 mt-0.5 text-accent-amber" />
          <p className="text-xs text-accent-amber leading-relaxed">
            This system does not automatically contact emergency services. All actions
            require explicit operator confirmation (R8.5). The action is recorded for audit
            purposes only.
          </p>
        </div>

        {/* Contact selector */}
        <Select
          label="Emergency Contact (optional)"
          value={contactId}
          onChange={(e) => setContactId(e.target.value)}
        >
          <option value="">— No specific contact —</option>
          {contacts
            .filter((c) => c.is_active)
            .sort((a, b) => a.priority - b.priority)
            .map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({serviceTypeLabel(c.service_type)}) — {c.phone}
              </option>
            ))}
        </Select>

        {/* Action type selector */}
        <div className="flex flex-col gap-1 w-full">
          <label className="text-xs font-medium uppercase tracking-widest text-text-muted">
            Action Type
          </label>
          <div className="grid grid-cols-2 gap-2">
            {ACTION_TYPE_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setActionType(opt.value)}
                className={[
                  'flex flex-col items-start gap-0.5 rounded-md border px-3 py-2 text-left transition-colors duration-150',
                  actionType === opt.value
                    ? 'border-accent-green/60 bg-accent-green/10 text-accent-green'
                    : 'border-border bg-bg-secondary text-text-secondary hover:border-border/80 hover:bg-bg-hover',
                ].join(' ')}
              >
                <span className="text-sm font-medium">{opt.label}</span>
                <span className="text-[11px] opacity-70 leading-tight">{opt.description}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Description */}
        <Textarea
          label="Notes / Description (optional)"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Add context about this action…"
          rows={3}
        />

        {/* Confirmation checkbox — required (R8.5) */}
        <div
          className={[
            'flex items-start gap-3 rounded-lg border p-3',
            confirmed
              ? 'border-accent-green/40 bg-accent-green/5'
              : 'border-border bg-bg-secondary',
          ].join(' ')}
        >
          <input
            id="action-confirm"
            type="checkbox"
            className="mt-0.5 h-4 w-4 rounded border-border bg-bg-secondary text-accent-green focus:ring-accent-green/40"
            checked={confirmed}
            onChange={(e) => {
              setConfirmed(e.target.checked);
              if (e.target.checked) setValidationError('');
            }}
          />
          <label htmlFor="action-confirm" className="text-sm text-text-primary leading-relaxed cursor-pointer select-none">
            I confirm this action is intentional. I understand that this platform does
            not automatically contact emergency services and that this record is for
            audit purposes.
          </label>
        </div>

        {validationError && (
          <p className="text-xs text-accent-red">{validationError}</p>
        )}
      </div>
    </Modal>
  );
}

// ── Response Action History Panel ──────────────────────────────────────────────

interface ActionHistoryPanelProps {
  incident: Incident;
  onClose: () => void;
}

const actionHistoryCols: TableColumn<ResponseAction>[] = [
  {
    key: 'action_type',
    header: 'Action',
    render: (row) => (
      <span className="font-mono text-xs text-accent-cyan uppercase">{row.action_type}</span>
    ),
  },
  {
    key: 'contact_name',
    header: 'Contact',
    render: (row) => (
      <span className="text-text-secondary text-xs">{row.contact_name ?? '—'}</span>
    ),
  },
  {
    key: 'operator_name',
    header: 'Operator',
    render: (row) => (
      <span className="text-text-secondary text-xs">{row.operator_name ?? '—'}</span>
    ),
  },
  {
    key: 'status',
    header: 'Status',
    render: (row) => <StatusBadge status={row.status} />,
  },
  {
    key: 'description',
    header: 'Notes',
    render: (row) => (
      <span className="text-text-muted text-xs line-clamp-2">{row.description ?? '—'}</span>
    ),
  },
  {
    key: 'created_at',
    header: 'Time',
    render: (row) => (
      <span className="text-text-muted text-xs whitespace-nowrap">{formatTs(row.created_at)}</span>
    ),
  },
];

function ActionHistoryPanel({ incident, onClose }: ActionHistoryPanelProps) {
  const { data: detail, isLoading } = useQuery<IncidentDetail>({
    queryKey: ['incidents', incident.id, 'detail'],
    queryFn: () => incidentsApi.get(incident.id),
    staleTime: 30_000,
  });

  const actions: ResponseAction[] = detail?.response_actions ?? [];

  return (
    <Card className="border-accent-cyan/20">
      <CardHeader
        action={
          <button
            type="button"
            onClick={onClose}
            aria-label="Close history panel"
            className="rounded p-1 text-text-muted hover:text-text-primary hover:bg-bg-hover transition-colors"
          >
            <X size={14} />
          </button>
        }
      >
        <div className="flex items-center gap-2 flex-wrap">
          <Clock size={14} className="text-accent-cyan shrink-0" />
          <span className="text-sm font-semibold text-text-primary">Response History</span>
          <Badge className="font-mono text-[10px] bg-accent-cyan/10 text-accent-cyan border-accent-cyan/30">
            {incident.id}
          </Badge>
        </div>
        <p className="text-xs text-text-secondary mt-0.5 truncate">{incident.title}</p>
      </CardHeader>

      <CardBody>
        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Spinner size="sm" />
          </div>
        ) : actions.length === 0 ? (
          <p className="text-sm text-text-muted text-center py-6">
            No response actions recorded yet.
          </p>
        ) : (
          <Table<ResponseAction>
            columns={actionHistoryCols}
            data={actions}
            rowKey={(r) => r.id}
            emptyState="No actions recorded."
          />
        )}
      </CardBody>
    </Card>
  );
}

// ── Contacts Table Section ─────────────────────────────────────────────────────

interface ContactsSectionProps {
  onSelectContact?: (c: EmergencyContact) => void;
}

function ContactsSection({ onSelectContact }: ContactsSectionProps) {
  const queryClient = useQueryClient();
  const [addOpen, setAddOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<EmergencyContact | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<EmergencyContact | null>(null);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['emergency-contacts'],
    queryFn: () => emergencyApi.listContacts(),
    staleTime: 30_000,
  });

  const contacts: EmergencyContact[] = data?.contacts ?? [];

  const invalidate = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: ['emergency-contacts'] });
  }, [queryClient]);

  const columns: TableColumn<EmergencyContact>[] = [
    {
      key: 'name',
      header: 'Name',
      render: (row) => (
        <div className="flex flex-col gap-0.5">
          <span className="text-text-primary font-medium text-sm">{row.name}</span>
          {row.role && <span className="text-text-muted text-xs">{row.role}</span>}
        </div>
      ),
    },
    {
      key: 'service_type',
      header: 'Type',
      render: (row) => (
        <Badge className="bg-accent-cyan/10 text-accent-cyan border-accent-cyan/30 uppercase text-[10px]">
          {serviceTypeLabel(row.service_type)}
        </Badge>
      ),
    },
    {
      key: 'phone',
      header: 'Phone',
      render: (row) => (
        <span className="font-mono text-sm text-text-primary">{row.phone}</span>
      ),
    },
    {
      key: 'email',
      header: 'Email',
      render: (row) => (
        <span className="text-text-secondary text-xs">{row.email ?? '—'}</span>
      ),
    },
    {
      key: 'priority',
      header: 'Priority',
      render: (row) => (
        <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-bg-secondary border border-border text-xs font-bold text-text-primary">
          {row.priority}
        </span>
      ),
      headerClassName: 'w-16',
    },
    {
      key: 'is_active',
      header: 'Status',
      render: (row) => <StatusBadge status={row.is_active ? 'active' : 'inactive'} />,
    },
    {
      key: 'actions',
      header: '',
      render: (row) => (
        <div className="flex items-center gap-1 justify-end">
          <Button
            variant="ghost"
            size="sm"
            onClick={(e) => { e.stopPropagation(); setEditTarget(row); }}
            aria-label={`Edit ${row.name}`}
          >
            <Pencil size={12} />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={(e) => { e.stopPropagation(); setDeleteTarget(row); }}
            aria-label={`Delete ${row.name}`}
            className="hover:text-accent-red hover:border-accent-red/30"
          >
            <Trash2 size={12} />
          </Button>
        </div>
      ),
      headerClassName: 'w-20',
    },
  ];

  return (
    <>
      <Card>
        <CardHeader
          action={
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => refetch()}
                disabled={isLoading}
                aria-label="Refresh contacts"
              >
                <RefreshCw size={12} className={isLoading ? 'animate-spin' : ''} />
              </Button>
              <Button variant="primary" size="sm" onClick={() => setAddOpen(true)}>
                <Plus size={12} />
                Add Contact
              </Button>
            </div>
          }
        >
          <div className="flex items-center gap-2">
            <Phone size={16} className="text-accent-green shrink-0" />
            <h2 className="text-base font-semibold text-text-primary">Emergency Contacts</h2>
            {!isLoading && (
              <Badge className="bg-bg-secondary border-border text-text-muted text-[10px]">
                {contacts.length}
              </Badge>
            )}
          </div>
        </CardHeader>

        <CardBody>
          {isError && (
            <div className="flex items-center gap-2 rounded-lg border border-accent-red/30 bg-accent-red/10 p-3 mb-4">
              <AlertTriangle size={14} className="text-accent-red shrink-0" />
              <p className="text-xs text-accent-red">Failed to load contacts.</p>
              <Button variant="danger" size="sm" onClick={() => refetch()} className="ml-auto">
                Retry
              </Button>
            </div>
          )}

          <Table<EmergencyContact>
            columns={columns}
            data={contacts}
            rowKey={(r) => r.id}
            loading={isLoading}
            loadingRows={4}
            emptyState={
              <div className="flex flex-col items-center gap-2 py-4 text-text-muted">
                <Phone size={24} className="opacity-30" />
                <p className="text-sm">No emergency contacts configured.</p>
                <Button variant="primary" size="sm" onClick={() => setAddOpen(true)}>
                  <Plus size={12} />
                  Add First Contact
                </Button>
              </div>
            }
            onRowClick={onSelectContact}
          />
        </CardBody>
      </Card>

      {/* Add modal */}
      {addOpen && (
        <ContactFormModal
          key="add"
          open={addOpen}
          onClose={() => setAddOpen(false)}
          onSaved={invalidate}
        />
      )}

      {/* Edit modal */}
      {editTarget && (
        <ContactFormModal
          key={`edit-${editTarget.id}`}
          open={!!editTarget}
          onClose={() => setEditTarget(null)}
          initial={editTarget}
          onSaved={invalidate}
        />
      )}

      {/* Delete confirmation */}
      <DeleteContactDialog
        contact={deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onDeleted={invalidate}
      />
    </>
  );
}

// ── Escalated Incidents Section ────────────────────────────────────────────────

interface EscalatedIncidentsSectionProps {
  onSelectIncident: (inc: Incident) => void;
  selectedIncidentId?: string;
}

function EscalatedIncidentsSection({
  onSelectIncident,
  selectedIncidentId,
}: EscalatedIncidentsSectionProps) {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['incidents', 'escalated'],
    queryFn: () =>
      incidentsApi.list({ verification_status: 'ESCALATED', page: 1, page_size: 50 }),
    refetchInterval: 20_000,
    staleTime: 15_000,
  });

  const incidents: Incident[] = data?.items ?? [];

  return (
    <Card>
      <CardHeader
        action={
          <Button
            variant="ghost"
            size="sm"
            onClick={() => refetch()}
            disabled={isLoading}
            aria-label="Refresh escalated incidents"
          >
            <RefreshCw size={12} className={isLoading ? 'animate-spin' : ''} />
          </Button>
        }
      >
        <div className="flex items-center gap-2 flex-wrap">
          <ShieldAlert size={16} className="text-accent-red shrink-0" />
          <h2 className="text-base font-semibold text-text-primary">Escalated Incidents</h2>
          {!isLoading && incidents.length > 0 && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold bg-accent-red/10 text-accent-red border border-accent-red/30">
              <span className="relative flex h-1.5 w-1.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-accent-red opacity-75" />
                <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-accent-red" />
              </span>
              {incidents.length}
            </span>
          )}
        </div>
      </CardHeader>

      <CardBody>
        {isError && (
          <div className="flex items-center gap-2 rounded-lg border border-accent-red/30 bg-accent-red/10 p-3 mb-3">
            <AlertTriangle size={14} className="text-accent-red shrink-0" />
            <p className="text-xs text-accent-red">Failed to load escalated incidents.</p>
          </div>
        )}

        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Spinner size="sm" />
          </div>
        ) : incidents.length === 0 ? (
          <p className="text-sm text-text-muted text-center py-6">
            No escalated incidents at this time.
          </p>
        ) : (
          <ul className="space-y-2">
            {incidents.map((inc) => (
              <li
                key={inc.id}
                className={[
                  'flex items-start gap-3 rounded-lg border p-3 cursor-pointer transition-colors duration-150',
                  selectedIncidentId === inc.id
                    ? 'border-accent-green/50 bg-accent-green/5'
                    : 'border-border bg-bg-secondary hover:border-border/80 hover:bg-bg-hover',
                ].join(' ')}
                onClick={() => onSelectIncident(inc)}
                role="button"
                aria-pressed={selectedIncidentId === inc.id}
              >
                <Zap size={14} className="mt-0.5 shrink-0 text-accent-amber" />
                <div className="flex-1 min-w-0 space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-[10px] text-text-muted">{inc.id}</span>
                    <SeverityBadge severity={inc.severity} />
                  </div>
                  <p className="text-sm text-text-primary font-medium truncate">{inc.title}</p>
                  {inc.camera_name && (
                    <p className="text-xs text-text-muted truncate">
                      Camera: {inc.camera_name}
                    </p>
                  )}
                </div>
                <Button
                  variant={selectedIncidentId === inc.id ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={(e) => { e.stopPropagation(); onSelectIncident(inc); }}
                  className="shrink-0"
                >
                  {selectedIncidentId === inc.id ? 'Selected' : 'Respond'}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function EmergencyResponsePage() {
  const queryClient = useQueryClient();
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);
  const [actionIncident, setActionIncident] = useState<Incident | null>(null);

  // Contacts list needed for the action modal
  const { data: contactsData } = useQuery({
    queryKey: ['emergency-contacts'],
    queryFn: () => emergencyApi.listContacts(),
    staleTime: 30_000,
  });
  const contacts: EmergencyContact[] = contactsData?.contacts ?? [];

  const handleIncidentSelect = useCallback((inc: Incident) => {
    setSelectedIncident((prev) => (prev?.id === inc.id ? null : inc));
  }, []);

  const handleActionRecorded = useCallback(() => {
    // Invalidate the incident detail so the history panel refreshes
    if (actionIncident) {
      queryClient.invalidateQueries({
        queryKey: ['incidents', actionIncident.id, 'detail'],
      });
    }
  }, [actionIncident, queryClient]);

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-3 flex-wrap">
          <h1 className="text-2xl font-bold text-text-primary">Emergency Response</h1>
          <Badge className="bg-accent-red/10 text-accent-red border-accent-red/30 uppercase text-[10px] font-bold tracking-widest">
            R8 Compliant
          </Badge>
        </div>
        <p className="text-text-secondary text-sm">
          Manage emergency contacts, respond to escalated incidents, and maintain an
          auditable action log. All real-world actions require explicit operator confirmation.
        </p>
      </div>

      {/* Top row: contacts table (full width) */}
      <ContactsSection />

      {/* Middle row: escalated incidents + action panel side by side on wide screens */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Escalated incidents */}
        <EscalatedIncidentsSection
          onSelectIncident={handleIncidentSelect}
          selectedIncidentId={selectedIncident?.id}
        />

        {/* Right column: action trigger + history */}
        <div className="space-y-4">
          {selectedIncident ? (
            <>
              {/* Action trigger card */}
              <Card className="border-accent-amber/20">
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <Zap size={15} className="text-accent-amber shrink-0" />
                    <span className="text-sm font-semibold text-text-primary">
                      Emergency Action Panel
                    </span>
                  </div>
                  <p className="text-xs text-text-secondary mt-0.5 truncate">
                    {selectedIncident.title}
                  </p>
                </CardHeader>
                <CardBody>
                  <div className="flex items-start gap-3 rounded-lg border border-accent-amber/30 bg-accent-amber/5 p-3 mb-4">
                    <AlertTriangle size={14} className="shrink-0 mt-0.5 text-accent-amber" />
                    <p className="text-xs text-accent-amber leading-relaxed">
                      This panel records operator actions for audit. The system does not
                      automatically contact any external service. Explicit confirmation is
                      required for every action (R8.5).
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {ACTION_TYPE_OPTIONS.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => setActionIncident(selectedIncident)}
                        className="flex items-center gap-1.5 rounded-md border border-border bg-bg-secondary px-3 py-1.5 text-xs text-text-secondary hover:border-accent-amber/50 hover:bg-accent-amber/5 hover:text-accent-amber transition-colors duration-150"
                      >
                        <Phone size={11} />
                        {opt.label}
                      </button>
                    ))}
                  </div>

                  <Button
                    variant="danger"
                    size="sm"
                    className="mt-4 w-full justify-center"
                    onClick={() => setActionIncident(selectedIncident)}
                  >
                    <Zap size={13} />
                    Open Action Form
                  </Button>
                </CardBody>
              </Card>

              {/* Response action history */}
              <ActionHistoryPanel
                incident={selectedIncident}
                onClose={() => setSelectedIncident(null)}
              />
            </>
          ) : (
            <Card className="flex flex-col items-center justify-center py-16 text-center border-dashed">
              <User size={32} className="text-text-muted opacity-30 mb-3" />
              <p className="text-sm text-text-muted">
                Select an escalated incident on the left to view its response history
                and record emergency actions.
              </p>
            </Card>
          )}
        </div>
      </div>

      {/* Emergency action modal (requires explicit confirmation) */}
      <EmergencyActionModal
        incident={actionIncident}
        contacts={contacts}
        onClose={() => setActionIncident(null)}
        onActionRecorded={handleActionRecorded}
      />
    </div>
  );
}
