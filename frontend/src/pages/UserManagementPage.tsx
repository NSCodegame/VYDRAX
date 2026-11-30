/**
 * UserManagementPage
 *
 * Super Administrator–only page for managing platform users.
 *
 * Features:
 *  - Access gate: non-super-admins see an "Access Denied" panel
 *  - Paginated user table with avatar initials, name, email, role badge, status,
 *    last-login, and per-row actions (Edit, Deactivate/Activate)
 *  - Add User modal — creates via adminApi.createUser()
 *  - Edit User modal — pre-populated form without required password; calls adminApi.updateUser()
 *  - Deactivate / Activate with confirmation dialog; super admin cannot deactivate themselves
 *  - All mutations invalidate the users query and show a toast
 */

import { useState, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  UserPlus,
  Pencil,
  UserCheck,
  UserX,
  RefreshCw,
  ShieldAlert,
  Search,
  AlertTriangle,
} from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Select } from '../components/ui/Select';
import { Modal } from '../components/ui/Modal';
import { Table } from '../components/ui/Table';
import type { TableColumn } from '../components/ui/Table';
import { Badge, StatusBadge } from '../components/ui/Badge';
import { toast } from '../components/ui/Toast';

import { adminApi } from '../services/adminApi';
import { useAuth } from '../contexts/AuthContext';
import { formatTimestamp } from '../utils/formatters';

import type { User, UserCreate, UserUpdate } from '../types';

// ── Constants ─────────────────────────────────────────────────────────────────

const SUPER_ADMIN_ROLE = 'Super Administrator';

/** The six RBAC roles supported by the platform (R1.4). */
const ROLE_OPTIONS = [
  'Super Administrator',
  'Security Administrator',
  'Surveillance Operator',
  'Emergency Response Operator',
  'Organisation Manager',
  'Read-only Analyst',
] as const;

type RoleName = (typeof ROLE_OPTIONS)[number];

/** Tailwind classes for each role badge — dark-navy accent palette. */
const ROLE_BADGE_CLASSES: Record<RoleName, string> = {
  'Super Administrator':
    'bg-accent-red/15 text-accent-red border border-accent-red/30',
  'Security Administrator':
    'bg-[rgba(255,107,53,0.15)] text-[#ff6b35] border border-[rgba(255,107,53,0.3)]',
  'Surveillance Operator':
    'bg-accent-amber/15 text-accent-amber border border-accent-amber/30',
  'Emergency Response Operator':
    'bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30',
  'Organisation Manager':
    'bg-[rgba(107,124,255,0.15)] text-[#6b7cff] border border-[rgba(107,124,255,0.3)]',
  'Read-only Analyst':
    'bg-bg-tertiary text-text-secondary border border-border',
};

function roleBadgeClass(role: string | null | undefined): string {
  return ROLE_BADGE_CLASSES[role as RoleName] ?? 'bg-bg-tertiary text-text-secondary border border-border';
}

// ── Form types ────────────────────────────────────────────────────────────────

interface UserFormState {
  first_name: string;
  last_name: string;
  email: string;
  role: string;
  password: string;
  is_active: boolean;
}

type UserFormErrors = Partial<Record<keyof UserFormState, string>>;

function emptyForm(): UserFormState {
  return {
    first_name: '',
    last_name: '',
    email: '',
    role: 'Surveillance Operator',
    password: '',
    is_active: true,
  };
}

function validateForm(form: UserFormState, isCreate: boolean): UserFormErrors {
  const errors: UserFormErrors = {};
  if (!form.first_name.trim()) errors.first_name = 'First name is required.';
  if (!form.last_name.trim()) errors.last_name = 'Last name is required.';
  if (!form.email.trim()) {
    errors.email = 'Email is required.';
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
    errors.email = 'Enter a valid email address.';
  }
  if (isCreate && !form.password) {
    errors.password = 'Password is required.';
  } else if (form.password && form.password.length < 8) {
    errors.password = 'Password must be at least 8 characters.';
  }
  return errors;
}

// ── Avatar initials ───────────────────────────────────────────────────────────

function getInitials(user: User): string {
  if (user.full_name) {
    const parts = user.full_name.trim().split(/\s+/);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return parts[0].slice(0, 2).toUpperCase();
  }
  return user.username.slice(0, 2).toUpperCase();
}

/** Deterministic background colour derived from user id or email. */
function avatarBg(user: User): string {
  const palette = [
    'bg-accent-green/20 text-accent-green',
    'bg-accent-cyan/20 text-accent-cyan',
    'bg-accent-amber/20 text-accent-amber',
    'bg-[rgba(255,107,53,0.2)] text-[#ff6b35]',
    'bg-[rgba(107,124,255,0.2)] text-[#6b7cff]',
  ];
  const seed = (user.email ?? user.username ?? '').charCodeAt(0) % palette.length;
  return palette[seed];
}

// ── UserForm sub-component ────────────────────────────────────────────────────

interface UserFormProps {
  form: UserFormState;
  errors: UserFormErrors;
  isCreate: boolean;
  onChange: (patch: Partial<UserFormState>) => void;
}

function UserForm({ form, errors, isCreate, onChange }: UserFormProps) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <Input
          label="First Name *"
          value={form.first_name}
          onChange={(e) => onChange({ first_name: e.target.value })}
          placeholder="Jane"
          error={errors.first_name}
          autoFocus={isCreate}
        />
        <Input
          label="Last Name *"
          value={form.last_name}
          onChange={(e) => onChange({ last_name: e.target.value })}
          placeholder="Smith"
          error={errors.last_name}
        />
      </div>

      <Input
        label="Email Address *"
        type="email"
        value={form.email}
        onChange={(e) => onChange({ email: e.target.value })}
        placeholder="jane.smith@example.com"
        error={errors.email}
      />

      <Select
        label="Role"
        value={form.role}
        onChange={(e) => onChange({ role: e.target.value })}
      >
        {ROLE_OPTIONS.map((r) => (
          <option key={r} value={r}>
            {r}
          </option>
        ))}
      </Select>

      {isCreate ? (
        <Input
          label="Password *"
          type="password"
          value={form.password}
          onChange={(e) => onChange({ password: e.target.value })}
          placeholder="Min. 8 characters"
          error={errors.password}
          helperText="Users will be prompted to change this on first login."
        />
      ) : (
        <Input
          label="New Password (optional)"
          type="password"
          value={form.password}
          onChange={(e) => onChange({ password: e.target.value })}
          placeholder="Leave blank to keep existing password"
          error={errors.password}
          helperText="Only fill in if you want to change the password."
        />
      )}

      {/* Active toggle */}
      <div className="flex items-center justify-between rounded-md border border-border bg-bg-tertiary/40 px-3 py-2.5">
        <div>
          <p className="text-sm font-medium text-text-primary">Active Account</p>
          <p className="text-xs text-text-muted mt-0.5">
            Inactive users cannot log in.
          </p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={form.is_active}
          onClick={() => onChange({ is_active: !form.is_active })}
          className={[
            'relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent',
            'transition-colors duration-200 ease-in-out',
            'focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-green/40',
            form.is_active ? 'bg-accent-green/60' : 'bg-bg-hover',
          ].join(' ')}
        >
          <span
            className={[
              'pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow-sm',
              'transform transition-transform duration-200 ease-in-out',
              form.is_active ? 'translate-x-5' : 'translate-x-0',
            ].join(' ')}
          />
        </button>
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function UserManagementPage() {
  const queryClient = useQueryClient();
  const { user: currentUser } = useAuth();

  const roleName = currentUser?.role?.name ?? '';
  const isSuperAdmin = roleName === SUPER_ADMIN_ROLE;

  // ── Search ────────────────────────────────────────────────────────────────
  const [search, setSearch] = useState('');

  // ── Modal state ───────────────────────────────────────────────────────────
  type ModalMode = 'create' | 'edit' | 'confirm-deactivate' | 'confirm-activate' | null;
  const [modalMode, setModalMode] = useState<ModalMode>(null);
  const [selectedUser, setSelectedUser] = useState<User | null>(null);

  // ── Form state ────────────────────────────────────────────────────────────
  const [form, setForm] = useState<UserFormState>(emptyForm());
  const [formErrors, setFormErrors] = useState<UserFormErrors>({});

  // ── Data fetch ────────────────────────────────────────────────────────────
  const {
    data,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['admin', 'users'],
    queryFn: () => adminApi.listUsers(),
    enabled: isSuperAdmin,
    staleTime: 30_000,
  });

  const users: User[] = data?.users ?? [];

  // ── Filtered users ────────────────────────────────────────────────────────
  const filtered = (() => {
    const q = search.toLowerCase().trim();
    if (!q) return users;
    return users.filter((u) =>
      u.full_name?.toLowerCase().includes(q) ||
      u.email.toLowerCase().includes(q) ||
      u.username.toLowerCase().includes(q) ||
      u.role?.toLowerCase().includes(q),
    );
  })();

  // ── Mutations ─────────────────────────────────────────────────────────────

  const createMutation = useMutation({
    mutationFn: (payload: UserCreate) => adminApi.createUser(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'users'] });
      toast.success('User created successfully.');
      closeModal();
    },
    onError: () => toast.error('Failed to create user.'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data: payload }: { id: string; data: UserUpdate }) =>
      adminApi.updateUser(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'users'] });
      toast.success('User updated.');
      closeModal();
    },
    onError: () => toast.error('Failed to update user.'),
  });

  // ── Helpers ───────────────────────────────────────────────────────────────

  /** Resolve the numeric role_id from a role name. We store the name in the form
   *  and look up the id from existing users since we don't have a /roles endpoint
   *  wired up here. Falls back to undefined if not found. */
  function roleIdFromName(name: string): number | undefined {
    const match = users.find((u) => u.role === name);
    return match?.role_id ?? undefined;
  }

  function closeModal() {
    setModalMode(null);
    setSelectedUser(null);
    setFormErrors({});
  }

  // ── Open handlers ─────────────────────────────────────────────────────────

  const openCreate = useCallback(() => {
    setForm(emptyForm());
    setFormErrors({});
    setSelectedUser(null);
    setModalMode('create');
  }, []);

  const openEdit = useCallback((user: User) => {
    // Decompose full_name back into first/last
    const parts = (user.full_name ?? '').trim().split(/\s+/);
    const first = parts[0] ?? '';
    const last = parts.slice(1).join(' ') ?? '';

    setForm({
      first_name: first,
      last_name: last,
      email: user.email,
      role: user.role ?? 'Read-only Analyst',
      password: '',
      is_active: user.is_active,
    });
    setFormErrors({});
    setSelectedUser(user);
    setModalMode('edit');
  }, []);

  const openDeactivate = useCallback((user: User) => {
    setSelectedUser(user);
    setModalMode('confirm-deactivate');
  }, []);

  const openActivate = useCallback((user: User) => {
    setSelectedUser(user);
    setModalMode('confirm-activate');
  }, []);

  // ── Submit handlers ───────────────────────────────────────────────────────

  function handleFormSave() {
    const isCreate = modalMode === 'create';
    const errors = validateForm(form, isCreate);
    setFormErrors(errors);
    if (Object.keys(errors).length) return;

    const full_name = `${form.first_name.trim()} ${form.last_name.trim()}`.trim();
    const username = form.email.split('@')[0].toLowerCase().replace(/[^a-z0-9_]/g, '_');

    if (isCreate) {
      const payload: UserCreate = {
        email: form.email.trim(),
        username,
        full_name,
        password: form.password,
        role_id: roleIdFromName(form.role),
        is_active: form.is_active,
      };
      createMutation.mutate(payload);
    } else if (selectedUser) {
      const payload: UserUpdate = {
        email: form.email.trim(),
        full_name,
        role_id: roleIdFromName(form.role),
        is_active: form.is_active,
      };
      if (form.password) {
        payload.password = form.password;
      }
      updateMutation.mutate({ id: String(selectedUser.id), data: payload });
    }
  }

  function handleConfirmDeactivate() {
    if (!selectedUser) return;
    updateMutation.mutate(
      { id: String(selectedUser.id), data: { is_active: false } },
      {
        onSuccess: () => {
          queryClient.invalidateQueries({ queryKey: ['admin', 'users'] });
          toast.warning(`${selectedUser.full_name ?? selectedUser.username} deactivated.`);
          closeModal();
        },
      },
    );
  }

  function handleConfirmActivate() {
    if (!selectedUser) return;
    updateMutation.mutate(
      { id: String(selectedUser.id), data: { is_active: true } },
      {
        onSuccess: () => {
          queryClient.invalidateQueries({ queryKey: ['admin', 'users'] });
          toast.success(`${selectedUser.full_name ?? selectedUser.username} activated.`);
          closeModal();
        },
      },
    );
  }

  // ── Access gate ───────────────────────────────────────────────────────────

  if (!isSuperAdmin) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-6 px-4 text-center">
        <div className="rounded-full bg-accent-red/10 border border-accent-red/30 p-5">
          <ShieldAlert size={40} className="text-accent-red" />
        </div>
        <div className="space-y-1">
          <h2 className="text-xl font-bold text-text-primary">Access Denied</h2>
          <p className="text-text-secondary text-sm max-w-sm">
            User Management is restricted to{' '}
            <span className="text-accent-red font-semibold">Super Administrator</span> accounts
            only.
          </p>
        </div>
        <Badge className="bg-accent-red/10 text-accent-red border border-accent-red/30 px-4 py-1.5 text-xs font-semibold uppercase tracking-wider">
          Super Administrator Only
        </Badge>
      </div>
    );
  }

  // ── Table columns ─────────────────────────────────────────────────────────

  const columns: TableColumn<User>[] = [
    {
      key: 'avatar',
      header: '',
      width: 'w-10',
      render: (u) => (
        <div
          className={[
            'w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0',
            avatarBg(u),
          ].join(' ')}
          aria-hidden="true"
          title={u.full_name ?? u.username}
        >
          {getInitials(u)}
        </div>
      ),
    },
    {
      key: 'name',
      header: 'User',
      sortable: true,
      render: (u) => (
        <div className="min-w-0">
          <p className="text-sm font-medium text-text-primary truncate">
            {u.full_name ?? u.username}
          </p>
          <p className="text-xs text-text-muted truncate">{u.username}</p>
        </div>
      ),
    },
    {
      key: 'email',
      header: 'Email',
      sortable: true,
      render: (u) => (
        <span className="text-sm text-text-secondary truncate">{u.email}</span>
      ),
    },
    {
      key: 'role',
      header: 'Role',
      render: (u) => (
        <span
          className={[
            'inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold',
            roleBadgeClass(u.role),
          ].join(' ')}
        >
          {u.role ?? '—'}
        </span>
      ),
    },
    {
      key: 'is_active',
      header: 'Status',
      render: (u) => (
        <StatusBadge status={u.is_active ? 'active' : 'inactive'} />
      ),
    },
    {
      key: 'last_login',
      header: 'Last Login',
      render: (u) => (
        <span className="text-xs text-text-muted whitespace-nowrap">
          {u.last_login ? formatTimestamp(u.last_login, 'full') : 'Never'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: '',
      cellClassName: 'text-right',
      headerClassName: 'text-right',
      render: (u) => {
        const isSelf = currentUser?.id === String(u.id);
        return (
          <div className="flex items-center justify-end gap-1">
            <Button
              variant="ghost"
              size="sm"
              onClick={(e) => { e.stopPropagation(); openEdit(u); }}
              aria-label={`Edit ${u.full_name ?? u.username}`}
            >
              <Pencil size={13} />
              Edit
            </Button>
            {u.is_active ? (
              <Button
                variant="ghost"
                size="sm"
                disabled={isSelf}
                title={isSelf ? 'You cannot deactivate yourself.' : undefined}
                onClick={(e) => { e.stopPropagation(); openDeactivate(u); }}
                className="text-accent-amber hover:text-accent-amber hover:bg-accent-amber/10"
                aria-label={`Deactivate ${u.full_name ?? u.username}`}
              >
                <UserX size={13} />
                Deactivate
              </Button>
            ) : (
              <Button
                variant="ghost"
                size="sm"
                onClick={(e) => { e.stopPropagation(); openActivate(u); }}
                className="text-accent-green hover:text-accent-green hover:bg-accent-green/10"
                aria-label={`Activate ${u.full_name ?? u.username}`}
              >
                <UserCheck size={13} />
                Activate
              </Button>
            )}
          </div>
        );
      },
    },
  ];

  // ── Render ────────────────────────────────────────────────────────────────

  const isMutating = createMutation.isPending || updateMutation.isPending;

  return (
    <div className="space-y-6">
      {/* ── Header ────────────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">User Management</h1>
          <p className="text-text-secondary text-sm mt-1">
            Manage platform accounts and role assignments
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => refetch()}
            disabled={isLoading}
            aria-label="Refresh users"
          >
            <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} />
            Refresh
          </Button>
          <Button variant="primary" size="sm" onClick={openCreate}>
            <UserPlus size={14} />
            Add User
          </Button>
        </div>
      </div>

      {/* ── Summary chips ────────────────────────────────────────────────── */}
      {!isLoading && users.length > 0 && (
        <div className="flex flex-wrap gap-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border border-border text-text-secondary bg-bg-tertiary/40">
            {users.length} total
          </span>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border border-accent-green/30 text-accent-green bg-accent-green/10">
            {users.filter((u) => u.is_active).length} active
          </span>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border border-border text-text-muted bg-bg-tertiary/40">
            {users.filter((u) => !u.is_active).length} inactive
          </span>
        </div>
      )}

      {/* ── Search bar ───────────────────────────────────────────────────── */}
      <Input
        startAdornment={<Search size={14} />}
        placeholder="Search by name, email, username or role…"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="max-w-sm"
      />

      {/* ── Error state ───────────────────────────────────────────────────── */}
      {isError && !isLoading && (
        <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-6 flex items-center gap-3 text-accent-red">
          <AlertTriangle size={18} className="shrink-0" />
          <span className="text-sm">Failed to load users. Check your connection and try again.</span>
          <Button variant="danger" size="sm" onClick={() => refetch()} className="ml-auto">
            Retry
          </Button>
        </div>
      )}

      {/* ── Table ─────────────────────────────────────────────────────────── */}
      {!isError && (
        <div className="rounded-xl border border-border bg-bg-secondary overflow-hidden">
          <Table<User>
            columns={columns}
            data={filtered}
            loading={isLoading}
            loadingRows={8}
            rowKey={(u) => u.id}
            emptyState={
              <div className="flex flex-col items-center gap-2 py-4 text-text-muted">
                <UserPlus size={28} className="opacity-40" />
                <span className="text-sm">
                  {search ? 'No users match your search.' : 'No users found.'}
                </span>
              </div>
            }
          />
        </div>
      )}

      {/* ── Create / Edit Modal ───────────────────────────────────────────── */}
      <Modal
        open={modalMode === 'create' || modalMode === 'edit'}
        onClose={closeModal}
        title={modalMode === 'create' ? 'Add User' : 'Edit User'}
        description={
          modalMode === 'create'
            ? 'Create a new platform account and assign a role.'
            : 'Update account details or change the assigned role.'
        }
        size="md"
        disableBackdropClose={isMutating}
        footer={
          <>
            <Button variant="ghost" size="sm" onClick={closeModal} disabled={isMutating}>
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={isMutating}
              onClick={handleFormSave}
            >
              {modalMode === 'create' ? 'Create User' : 'Save Changes'}
            </Button>
          </>
        }
      >
        <UserForm
          form={form}
          errors={formErrors}
          isCreate={modalMode === 'create'}
          onChange={(patch) => setForm((prev) => ({ ...prev, ...patch }))}
        />
      </Modal>

      {/* ── Deactivate confirmation ───────────────────────────────────────── */}
      <Modal
        open={modalMode === 'confirm-deactivate'}
        onClose={closeModal}
        title="Deactivate User"
        size="sm"
        footer={
          <>
            <Button variant="ghost" size="sm" onClick={closeModal} disabled={isMutating}>
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              loading={isMutating}
              onClick={handleConfirmDeactivate}
            >
              Deactivate
            </Button>
          </>
        }
      >
        <div className="flex gap-3 items-start">
          <div className="shrink-0 mt-0.5 rounded-full bg-accent-amber/10 border border-accent-amber/30 p-2">
            <UserX size={18} className="text-accent-amber" />
          </div>
          <div className="space-y-1">
            <p className="text-sm text-text-primary">
              Deactivate{' '}
              <span className="font-semibold">
                {selectedUser?.full_name ?? selectedUser?.username}
              </span>
              ?
            </p>
            <p className="text-xs text-text-muted">
              This user will no longer be able to log in. You can re-activate their
              account at any time.
            </p>
          </div>
        </div>
      </Modal>

      {/* ── Activate confirmation ─────────────────────────────────────────── */}
      <Modal
        open={modalMode === 'confirm-activate'}
        onClose={closeModal}
        title="Activate User"
        size="sm"
        footer={
          <>
            <Button variant="ghost" size="sm" onClick={closeModal} disabled={isMutating}>
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={isMutating}
              onClick={handleConfirmActivate}
            >
              Activate
            </Button>
          </>
        }
      >
        <div className="flex gap-3 items-start">
          <div className="shrink-0 mt-0.5 rounded-full bg-accent-green/10 border border-accent-green/30 p-2">
            <UserCheck size={18} className="text-accent-green" />
          </div>
          <div className="space-y-1">
            <p className="text-sm text-text-primary">
              Activate{' '}
              <span className="font-semibold">
                {selectedUser?.full_name ?? selectedUser?.username}
              </span>
              ?
            </p>
            <p className="text-xs text-text-muted">
              This user will regain access to the platform under their current role.
            </p>
          </div>
        </div>
      </Modal>
    </div>
  );
}
