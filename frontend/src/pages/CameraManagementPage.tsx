/**
 * CameraManagementPage — full camera CRUD with zone configuration
 *
 * Features:
 *  - Paginated camera table (name, type, location, resolution, FPS, status)
 *  - Add / Edit / Delete modals with inline validation
 *  - Connect / Disconnect per-camera actions
 *  - Restricted zone configuration panel (expandable per camera)
 *  - Search + filter bar (status, location, type)
 *  - RBAC via useAuth — Operators and above can write; Read-only Analysts see read-only view
 */

import { useState, useMemo, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Plus,
  Pencil,
  Trash2,
  Wifi,
  WifiOff,
  Search,
  ChevronDown,
  ChevronUp,
  Shield,
  MapPin,
  Video,
  RefreshCw,
  AlertCircle,
} from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Select } from '../components/ui/Select';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';
import { Textarea } from '../components/ui/Textarea';
import { toast } from '../components/ui/Toast';

import { camerasApi, locationsApi } from '../services/camerasApi';
import { useAuth } from '../contexts/AuthContext';
import { cameraStatusColors, statusDotClass } from '../utils/severity';

import type {
  Camera,
  CameraCreate,
  CameraUpdate,
  Location,
  RestrictedZone,
  RestrictedZoneCreate,
  CameraType,
  CameraStatus,
} from '../types';

// ── Constants ─────────────────────────────────────────────────────────────────

const CAMERA_TYPE_OPTIONS: { value: CameraType; label: string }[] = [
  { value: 'IP' as CameraType, label: 'IP Camera' },
  { value: 'USB' as CameraType, label: 'USB Camera' },
  { value: 'RTSP' as CameraType, label: 'RTSP Stream' },
  { value: 'FILE' as CameraType, label: 'Video File' },
];

const STATUS_OPTIONS: { value: CameraStatus | ''; label: string }[] = [
  { value: '', label: 'All Statuses' },
  { value: 'ONLINE' as CameraStatus, label: 'Online' },
  { value: 'OFFLINE' as CameraStatus, label: 'Offline' },
  { value: 'MAINTENANCE' as CameraStatus, label: 'Maintenance' },
  { value: 'ERROR' as CameraStatus, label: 'Error' },
];

const SEVERITY_OPTIONS = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'];
const ZONE_TYPE_OPTIONS = ['INTRUSION', 'LOITERING', 'CROWD', 'PERIMETER', 'CUSTOM'];

// RBAC: roles that can write cameras
const WRITE_ROLES = [
  'Super Administrator',
  'Security Administrator',
  'Organisation Manager',
  'Surveillance Operator',
  'Emergency Response Operator',
];

// ── Helpers ───────────────────────────────────────────────────────────────────

function emptyForm(): CameraFormState {
  return {
    name: '',
    description: '',
    camera_type: 'IP' as CameraType,
    stream_url: '',
    location_id: '',
    resolution: '',
    fps: '',
  };
}

function emptyZoneForm(): ZoneFormState {
  return {
    name: '',
    description: '',
    zone_type: 'INTRUSION',
    polygon_coords_raw: '[[0,0],[1,0],[1,1],[0,1]]',
    severity: 'MEDIUM',
    schedule_raw: '',
  };
}

function validateCameraForm(f: CameraFormState): Partial<Record<keyof CameraFormState, string>> {
  const errors: Partial<Record<keyof CameraFormState, string>> = {};
  if (!f.name.trim()) errors.name = 'Name is required.';
  if (f.name.trim().length > 255) errors.name = 'Name must be 255 characters or fewer.';
  if (f.fps && (isNaN(Number(f.fps)) || Number(f.fps) < 1 || Number(f.fps) > 120)) {
    errors.fps = 'FPS must be between 1 and 120.';
  }
  return errors;
}

function validateZoneForm(f: ZoneFormState): Partial<Record<keyof ZoneFormState, string>> {
  const errors: Partial<Record<keyof ZoneFormState, string>> = {};
  if (!f.name.trim()) errors.name = 'Zone name is required.';
  try {
    const parsed = JSON.parse(f.polygon_coords_raw);
    if (!Array.isArray(parsed) || parsed.length < 3) {
      errors.polygon_coords_raw = 'Polygon must be a JSON array with at least 3 coordinate pairs.';
    }
  } catch {
    errors.polygon_coords_raw = 'Invalid JSON. Expected format: [[x1,y1],[x2,y2],…]';
  }
  if (f.schedule_raw.trim()) {
    try {
      JSON.parse(f.schedule_raw);
    } catch {
      errors.schedule_raw = 'Invalid JSON schedule.';
    }
  }
  return errors;
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface CameraFormState {
  name: string;
  description: string;
  camera_type: CameraType;
  stream_url: string;
  location_id: string;
  resolution: string;
  fps: string;
}

interface ZoneFormState {
  name: string;
  description: string;
  zone_type: string;
  polygon_coords_raw: string;
  severity: string;
  schedule_raw: string;
}

// ── Sub-components ────────────────────────────────────────────────────────────

interface CameraFormProps {
  form: CameraFormState;
  errors: Partial<Record<keyof CameraFormState, string>>;
  locations: Location[];
  onChange: (patch: Partial<CameraFormState>) => void;
}

function CameraForm({ form, errors, locations, onChange }: CameraFormProps) {
  return (
    <div className="space-y-4">
      <Input
        label="Camera Name *"
        value={form.name}
        onChange={(e) => onChange({ name: e.target.value })}
        placeholder="e.g. Main Entrance CAM-01"
        error={errors.name}
      />
      <Textarea
        label="Description"
        value={form.description}
        onChange={(e) => onChange({ description: e.target.value })}
        placeholder="Optional description"
        rows={2}
      />
      <div className="grid grid-cols-2 gap-4">
        <Select
          label="Camera Type"
          value={form.camera_type}
          onChange={(e) => onChange({ camera_type: e.target.value as CameraType })}
        >
          {CAMERA_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
        <Select
          label="Location"
          value={form.location_id}
          onChange={(e) => onChange({ location_id: e.target.value })}
        >
          <option value="">— No Location —</option>
          {locations.map((l) => (
            <option key={l.id} value={l.id}>
              {l.name}
            </option>
          ))}
        </Select>
      </div>
      <Input
        label="Stream URL"
        value={form.stream_url}
        onChange={(e) => onChange({ stream_url: e.target.value })}
        placeholder="rtsp://192.168.1.100:554/stream"
        helperText="RTSP, HTTP, or file path"
      />
      <div className="grid grid-cols-2 gap-4">
        <Input
          label="Resolution"
          value={form.resolution}
          onChange={(e) => onChange({ resolution: e.target.value })}
          placeholder="1920x1080"
        />
        <Input
          label="FPS"
          type="number"
          value={form.fps}
          onChange={(e) => onChange({ fps: e.target.value })}
          placeholder="25"
          min={1}
          max={120}
          error={errors.fps}
        />
      </div>
    </div>
  );
}

interface ZoneFormProps {
  form: ZoneFormState;
  errors: Partial<Record<keyof ZoneFormState, string>>;
  onChange: (patch: Partial<ZoneFormState>) => void;
}

function ZoneForm({ form, errors, onChange }: ZoneFormProps) {
  return (
    <div className="space-y-4">
      <Input
        label="Zone Name *"
        value={form.name}
        onChange={(e) => onChange({ name: e.target.value })}
        placeholder="e.g. Server Room Perimeter"
        error={errors.name}
      />
      <Textarea
        label="Description"
        value={form.description}
        onChange={(e) => onChange({ description: e.target.value })}
        placeholder="Optional zone description"
        rows={2}
      />
      <div className="grid grid-cols-2 gap-4">
        <Select
          label="Zone Type"
          value={form.zone_type}
          onChange={(e) => onChange({ zone_type: e.target.value })}
        >
          {ZONE_TYPE_OPTIONS.map((z) => (
            <option key={z} value={z}>
              {z}
            </option>
          ))}
        </Select>
        <Select
          label="Severity"
          value={form.severity}
          onChange={(e) => onChange({ severity: e.target.value })}
        >
          {SEVERITY_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </Select>
      </div>
      <Textarea
        label="Polygon Coordinates (JSON) *"
        value={form.polygon_coords_raw}
        onChange={(e) => onChange({ polygon_coords_raw: e.target.value })}
        placeholder='[[0,0],[1,0],[1,1],[0,1]]'
        rows={3}
        error={errors.polygon_coords_raw}
        helperText="Array of [x, y] pairs (normalised 0.0–1.0)"
      />
      <Textarea
        label="Schedule (JSON, optional)"
        value={form.schedule_raw}
        onChange={(e) => onChange({ schedule_raw: e.target.value })}
        placeholder='{"start": "08:00", "end": "20:00", "days": ["mon","fri"]}'
        rows={2}
        error={errors.schedule_raw}
        helperText="Leave blank for always-active"
      />
    </div>
  );
}

// ── Restricted Zone Panel ─────────────────────────────────────────────────────

interface ZonePanelProps {
  camera: Camera;
  canWrite: boolean;
}

function ZonePanel({ camera, canWrite }: ZonePanelProps) {
  const queryClient = useQueryClient();
  const [showAddZone, setShowAddZone] = useState(false);
  const [zoneForm, setZoneForm] = useState<ZoneFormState>(emptyZoneForm());
  const [zoneErrors, setZoneErrors] = useState<Partial<Record<keyof ZoneFormState, string>>>({});

  // Fetch zones for this camera from the backend.
  // The /api/cameras/{id}/zones endpoint may not be implemented yet —
  // the query will simply return an empty list if it 404s.
  const { data: zones = [], isLoading: zonesLoading } = useQuery<RestrictedZone[]>({
    queryKey: ['cameras', camera.id, 'zones'],
    queryFn: async () => {
      try {
        const res = await import('../services/api').then((m) =>
          m.api.get<{ zones: RestrictedZone[]; total: number }>(
            `/api/cameras/${camera.id}/zones`,
          ),
        );
        return res.data.zones ?? [];
      } catch {
        return [];
      }
    },
    staleTime: 60_000,
  });

  const addZoneMutation = useMutation({
    mutationFn: async (data: RestrictedZoneCreate) => {
      const { api } = await import('../services/api');
      const res = await api.post<RestrictedZone>(
        `/api/cameras/${camera.id}/zones`,
        data,
      );
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cameras', camera.id, 'zones'] });
      toast.success('Restricted zone added.');
      setShowAddZone(false);
      setZoneForm(emptyZoneForm());
    },
    onError: () => {
      toast.error('Failed to add zone.', {
        description: 'The zone API endpoint may not be enabled yet.',
      });
    },
  });

  function handleAddZone() {
    const errs = validateZoneForm(zoneForm);
    setZoneErrors(errs);
    if (Object.keys(errs).length) return;
    const payload: RestrictedZoneCreate = {
      name: zoneForm.name.trim(),
      description: zoneForm.description.trim() || undefined,
      location_id: camera.location_id ?? '',
      camera_id: camera.id,
      zone_type: zoneForm.zone_type,
      polygon_coords: JSON.parse(zoneForm.polygon_coords_raw),
      severity: zoneForm.severity,
      schedule: zoneForm.schedule_raw.trim()
        ? JSON.parse(zoneForm.schedule_raw)
        : undefined,
    };
    addZoneMutation.mutate(payload);
  }

  return (
    <div className="border-t border-border bg-bg-primary/40 px-4 py-3 space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-text-muted uppercase tracking-widest flex items-center gap-1.5">
          <Shield size={12} />
          Restricted Zones
        </span>
        {canWrite && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowAddZone((p) => !p)}
          >
            <Plus size={12} />
            Add Zone
          </Button>
        )}
      </div>

      {zonesLoading && (
        <div className="flex justify-center py-2">
          <Spinner size="sm" />
        </div>
      )}

      {!zonesLoading && zones.length === 0 && !showAddZone && (
        <p className="text-xs text-text-muted italic">No restricted zones configured for this camera.</p>
      )}

      {zones.length > 0 && (
        <div className="space-y-1.5">
          {zones.map((zone) => (
            <div
              key={zone.id}
              className="flex items-center justify-between rounded-md bg-bg-secondary border border-border px-3 py-2"
            >
              <div className="min-w-0">
                <span className="text-sm font-medium text-text-primary truncate block">
                  {zone.name}
                </span>
                <span className="text-xs text-text-muted">
                  {zone.zone_type} · {zone.severity}
                  {!zone.is_active && ' · Inactive'}
                </span>
              </div>
              <StatusBadge status={zone.is_active ? 'active' : 'inactive'} />
            </div>
          ))}
        </div>
      )}

      {showAddZone && canWrite && (
        <div className="rounded-md border border-border bg-bg-secondary p-4 space-y-4">
          <p className="text-sm font-medium text-text-primary">New Restricted Zone</p>
          <ZoneForm
            form={zoneForm}
            errors={zoneErrors}
            onChange={(patch) => setZoneForm((p) => ({ ...p, ...patch }))}
          />
          <div className="flex gap-2 justify-end">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setShowAddZone(false);
                setZoneForm(emptyZoneForm());
                setZoneErrors({});
              }}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={addZoneMutation.isPending}
              onClick={handleAddZone}
            >
              Save Zone
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function CameraManagementPage() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const roleName = user?.role?.name ?? '';
  const canWrite = WRITE_ROLES.includes(roleName);
  const canDelete = roleName === 'Super Administrator';

  // ── Filter state ──────────────────────────────────────────────────────────
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<CameraStatus | ''>('');
  const [locationFilter, setLocationFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState<CameraType | ''>('');

  // ── Modal state ───────────────────────────────────────────────────────────
  type ModalMode = 'add' | 'edit' | 'delete' | null;
  const [modalMode, setModalMode] = useState<ModalMode>(null);
  const [selectedCamera, setSelectedCamera] = useState<Camera | null>(null);

  // ── Expanded zone panels ──────────────────────────────────────────────────
  const [expandedZones, setExpandedZones] = useState<Set<string>>(new Set());

  // ── Form state ────────────────────────────────────────────────────────────
  const [form, setForm] = useState<CameraFormState>(emptyForm());
  const [formErrors, setFormErrors] = useState<
    Partial<Record<keyof CameraFormState, string>>
  >({});

  // ── Connecting state (per camera id) ─────────────────────────────────────
  const [connectingIds, setConnectingIds] = useState<Set<string>>(new Set());

  // ── Queries ───────────────────────────────────────────────────────────────

  const {
    data: cameraList,
    isLoading: camerasLoading,
    isError: camerasError,
    refetch: refetchCameras,
  } = useQuery({
    queryKey: ['cameras', 'list'],
    queryFn: () => camerasApi.list(),
    staleTime: 15_000,
  });

  const { data: locationList } = useQuery({
    queryKey: ['locations', 'list'],
    queryFn: () => locationsApi.list(),
    staleTime: 60_000,
  });

  const cameras: Camera[] = cameraList?.cameras ?? [];
  const locations: Location[] = (locationList as { locations?: Location[] })?.locations ?? [];

  // ── Filtered cameras ──────────────────────────────────────────────────────

  const filteredCameras = useMemo(() => {
    const q = search.toLowerCase().trim();
    return cameras.filter((c) => {
      if (q && !c.name.toLowerCase().includes(q) && !c.location_name?.toLowerCase().includes(q))
        return false;
      if (statusFilter && c.status !== statusFilter) return false;
      if (locationFilter && c.location_id !== locationFilter) return false;
      if (typeFilter && c.camera_type !== typeFilter) return false;
      return true;
    });
  }, [cameras, search, statusFilter, locationFilter, typeFilter]);

  // ── Mutations ─────────────────────────────────────────────────────────────

  const createMutation = useMutation({
    mutationFn: (data: CameraCreate) => camerasApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
      toast.success('Camera added successfully.');
      closeModal();
    },
    onError: () => toast.error('Failed to add camera.'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: CameraUpdate }) =>
      camerasApi.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
      toast.success('Camera updated.');
      closeModal();
    },
    onError: () => toast.error('Failed to update camera.'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => camerasApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
      toast.success('Camera deleted.');
      closeModal();
    },
    onError: () => toast.error('Failed to delete camera.'),
  });

  // ── Handlers ──────────────────────────────────────────────────────────────

  const openAdd = useCallback(() => {
    setForm(emptyForm());
    setFormErrors({});
    setSelectedCamera(null);
    setModalMode('add');
  }, []);

  const openEdit = useCallback((camera: Camera) => {
    setForm({
      name: camera.name,
      description: camera.description ?? '',
      camera_type: camera.camera_type,
      stream_url: camera.stream_url ?? '',
      location_id: camera.location_id ?? '',
      resolution: camera.resolution ?? '',
      fps: camera.fps != null ? String(camera.fps) : '',
    });
    setFormErrors({});
    setSelectedCamera(camera);
    setModalMode('edit');
  }, []);

  const openDelete = useCallback((camera: Camera) => {
    setSelectedCamera(camera);
    setModalMode('delete');
  }, []);

  const closeModal = useCallback(() => {
    setModalMode(null);
    setSelectedCamera(null);
  }, []);

  function handleFormSave() {
    const errs = validateCameraForm(form);
    setFormErrors(errs);
    if (Object.keys(errs).length) return;

    const payload: CameraCreate = {
      name: form.name.trim(),
      description: form.description.trim() || undefined,
      camera_type: form.camera_type,
      stream_url: form.stream_url.trim() || undefined,
      location_id: form.location_id || undefined,
      resolution: form.resolution.trim() || undefined,
      fps: form.fps ? Number(form.fps) : undefined,
    };

    if (modalMode === 'add') {
      createMutation.mutate(payload);
    } else if (modalMode === 'edit' && selectedCamera) {
      updateMutation.mutate({ id: selectedCamera.id, data: payload });
    }
  }

  async function handleConnect(camera: Camera) {
    setConnectingIds((p) => new Set(p).add(camera.id));
    try {
      await camerasApi.connect(camera.id, {
        stream_url: camera.stream_url ?? '',
      });
      queryClient.invalidateQueries({ queryKey: ['cameras'] });
      toast.success(`${camera.name} connected.`);
    } catch {
      toast.error(`Failed to connect ${camera.name}.`);
    } finally {
      setConnectingIds((p) => {
        const next = new Set(p);
        next.delete(camera.id);
        return next;
      });
    }
  }

  function toggleZonePanel(cameraId: string) {
    setExpandedZones((prev) => {
      const next = new Set(prev);
      if (next.has(cameraId)) next.delete(cameraId);
      else next.add(cameraId);
      return next;
    });
  }

  // ── Render ────────────────────────────────────────────────────────────────

  const isMutating =
    createMutation.isPending || updateMutation.isPending || deleteMutation.isPending;

  return (
    <div className="space-y-6">
      {/* ── Page Header ───────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">Camera Management</h1>
          <p className="text-text-secondary text-sm mt-1">
            Register, configure and monitor surveillance cameras
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => refetchCameras()}
            disabled={camerasLoading}
          >
            <RefreshCw size={14} className={camerasLoading ? 'animate-spin' : ''} />
            Refresh
          </Button>
          {canWrite && (
            <Button variant="primary" size="sm" onClick={openAdd}>
              <Plus size={14} />
              Add Camera
            </Button>
          )}
        </div>
      </div>

      {/* ── Filter Bar ────────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row gap-3">
        <Input
          startAdornment={<Search size={14} />}
          placeholder="Search by name or location…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="sm:max-w-xs"
        />
        <Select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as CameraStatus | '')}
          className="sm:max-w-[160px]"
        >
          {STATUS_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
        <Select
          value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)}
          className="sm:max-w-[160px]"
        >
          <option value="">All Locations</option>
          {locations.map((l) => (
            <option key={l.id} value={l.id}>
              {l.name}
            </option>
          ))}
        </Select>
        <Select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value as CameraType | '')}
          className="sm:max-w-[140px]"
        >
          <option value="">All Types</option>
          {CAMERA_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
      </div>

      {/* ── Summary Chips ─────────────────────────────────────────────────── */}
      {!camerasLoading && cameras.length > 0 && (
        <div className="flex flex-wrap gap-2 text-xs">
          {(['ONLINE', 'OFFLINE', 'MAINTENANCE', 'ERROR'] as CameraStatus[]).map((s) => {
            const count = cameras.filter((c) => c.status === s).length;
            return (
              <button
                key={s}
                onClick={() => setStatusFilter(statusFilter === s ? '' : s)}
                className={[
                  'flex items-center gap-1.5 px-2.5 py-1 rounded-full border font-medium transition-colors',
                  statusFilter === s
                    ? cameraStatusColors[s] + ' border-current'
                    : 'border-border text-text-secondary hover:bg-bg-hover',
                ].join(' ')}
              >
                <span className={['w-1.5 h-1.5 rounded-full', statusDotClass(s)].join(' ')} />
                {s} {count}
              </button>
            );
          })}
        </div>
      )}

      {/* ── Main Content ──────────────────────────────────────────────────── */}
      {camerasLoading && (
        <div className="flex items-center justify-center py-20">
          <Spinner size="lg" />
        </div>
      )}

      {camerasError && !camerasLoading && (
        <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-6 flex items-center gap-3 text-accent-red">
          <AlertCircle size={18} className="shrink-0" />
          <span className="text-sm">Failed to load cameras. Check your connection and try again.</span>
        </div>
      )}

      {!camerasLoading && !camerasError && (
        <>
          {filteredCameras.length === 0 ? (
            <div className="rounded-lg border border-border bg-bg-secondary p-10 text-center">
              <Video size={32} className="mx-auto text-text-muted mb-3" />
              <p className="text-text-secondary text-sm">
                {cameras.length === 0
                  ? 'No cameras registered yet.'
                  : 'No cameras match the current filters.'}
              </p>
              {canWrite && cameras.length === 0 && (
                <Button variant="primary" size="sm" onClick={openAdd} className="mt-4">
                  <Plus size={14} />
                  Add First Camera
                </Button>
              )}
            </div>
          ) : (
            <div className="rounded-xl border border-border bg-bg-secondary overflow-hidden">
              {/* Table header */}
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border bg-bg-tertiary/50">
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-text-muted">
                        Camera
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-text-muted">
                        Type
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-text-muted hidden md:table-cell">
                        Location
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-text-muted hidden lg:table-cell">
                        Resolution
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-text-muted hidden lg:table-cell">
                        FPS
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-text-muted">
                        Status
                      </th>
                      <th className="px-4 py-3 text-right text-xs font-semibold uppercase tracking-widest text-text-muted">
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {filteredCameras.map((camera) => {
                      const isExpanded = expandedZones.has(camera.id);
                      const isConnecting = connectingIds.has(camera.id);
                      const canConnect =
                        canWrite &&
                        (camera.status === 'OFFLINE' || camera.status === 'ERROR');

                      return (
                        <>
                          <tr
                            key={camera.id}
                            className="hover:bg-bg-hover/40 transition-colors"
                          >
                            {/* Camera name */}
                            <td className="px-4 py-3">
                              <div className="flex items-center gap-2 min-w-0">
                                <span
                                  className={[
                                    'w-2 h-2 rounded-full shrink-0',
                                    statusDotClass(camera.status),
                                    camera.status === 'ONLINE' ? 'shadow-[0_0_6px_currentColor]' : '',
                                  ].join(' ')}
                                />
                                <span className="font-medium text-text-primary truncate max-w-[180px]">
                                  {camera.name}
                                </span>
                              </div>
                              {camera.description && (
                                <p className="text-xs text-text-muted mt-0.5 ml-4 truncate max-w-[200px]">
                                  {camera.description}
                                </p>
                              )}
                            </td>

                            {/* Type */}
                            <td className="px-4 py-3 text-text-secondary">
                              {camera.camera_type}
                            </td>

                            {/* Location */}
                            <td className="px-4 py-3 hidden md:table-cell">
                              {camera.location_name ? (
                                <span className="flex items-center gap-1 text-text-secondary">
                                  <MapPin size={12} className="shrink-0" />
                                  {camera.location_name}
                                </span>
                              ) : (
                                <span className="text-text-muted">—</span>
                              )}
                            </td>

                            {/* Resolution */}
                            <td className="px-4 py-3 hidden lg:table-cell text-text-secondary">
                              {camera.resolution ?? '—'}
                            </td>

                            {/* FPS */}
                            <td className="px-4 py-3 hidden lg:table-cell text-text-secondary">
                              {camera.fps != null ? `${camera.fps}fps` : '—'}
                            </td>

                            {/* Status badge */}
                            <td className="px-4 py-3">
                              <StatusBadge status={camera.status.toLowerCase()} />
                            </td>

                            {/* Actions */}
                            <td className="px-4 py-3">
                              <div className="flex items-center justify-end gap-1">
                                {/* Connect button — only for OFFLINE/ERROR */}
                                {canConnect && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    loading={isConnecting}
                                    onClick={() => handleConnect(camera)}
                                    title="Connect camera"
                                  >
                                    <Wifi size={14} />
                                  </Button>
                                )}
                                {/* Disconnect/online indicator */}
                                {camera.status === 'ONLINE' && canWrite && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    className="text-accent-green opacity-60 hover:opacity-100"
                                    title="Camera online"
                                    disabled
                                  >
                                    <WifiOff size={14} />
                                  </Button>
                                )}
                                {/* Zone toggle */}
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => toggleZonePanel(camera.id)}
                                  title="Configure restricted zones"
                                  className={isExpanded ? 'text-accent-cyan' : ''}
                                >
                                  <Shield size={14} />
                                </Button>
                                {/* Edit */}
                                {canWrite && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => openEdit(camera)}
                                    title="Edit camera"
                                  >
                                    <Pencil size={14} />
                                  </Button>
                                )}
                                {/* Delete */}
                                {canDelete && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => openDelete(camera)}
                                    title="Delete camera"
                                    className="hover:text-accent-red"
                                  >
                                    <Trash2 size={14} />
                                  </Button>
                                )}
                                {/* Expand zone indicator */}
                                <span className="text-text-muted ml-1">
                                  {isExpanded ? (
                                    <ChevronUp size={14} />
                                  ) : (
                                    <ChevronDown size={14} />
                                  )}
                                </span>
                              </div>
                            </td>
                          </tr>

                          {/* Zone panel row */}
                          {isExpanded && (
                            <tr key={`${camera.id}-zones`}>
                              <td colSpan={7} className="p-0">
                                <ZonePanel camera={camera} canWrite={canWrite} />
                              </td>
                            </tr>
                          )}
                        </>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {/* Footer count */}
              <div className="border-t border-border px-4 py-2.5 text-xs text-text-muted flex items-center justify-between">
                <span>
                  Showing {filteredCameras.length} of {cameras.length} camera
                  {cameras.length !== 1 ? 's' : ''}
                </span>
                {filteredCameras.length !== cameras.length && (
                  <button
                    className="text-accent-cyan hover:underline"
                    onClick={() => {
                      setSearch('');
                      setStatusFilter('');
                      setLocationFilter('');
                      setTypeFilter('');
                    }}
                  >
                    Clear filters
                  </button>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {/* ── Add / Edit Camera Modal ────────────────────────────────────────── */}
      <Modal
        open={modalMode === 'add' || modalMode === 'edit'}
        onClose={closeModal}
        title={modalMode === 'add' ? 'Add Camera' : 'Edit Camera'}
        description={
          modalMode === 'add'
            ? 'Register a new surveillance camera'
            : `Editing: ${selectedCamera?.name}`
        }
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={closeModal} disabled={isMutating}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={handleFormSave}
              loading={isMutating}
            >
              {modalMode === 'add' ? 'Add Camera' : 'Save Changes'}
            </Button>
          </>
        }
      >
        <CameraForm
          form={form}
          errors={formErrors}
          locations={locations}
          onChange={(patch) => setForm((p) => ({ ...p, ...patch }))}
        />
      </Modal>

      {/* ── Delete Confirmation Modal ──────────────────────────────────────── */}
      <Modal
        open={modalMode === 'delete'}
        onClose={closeModal}
        title="Delete Camera"
        size="sm"
        footer={
          <>
            <Button variant="ghost" onClick={closeModal} disabled={isMutating}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={deleteMutation.isPending}
              onClick={() => selectedCamera && deleteMutation.mutate(selectedCamera.id)}
            >
              Delete
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="flex items-start gap-3 p-3 rounded-lg bg-accent-red/10 border border-accent-red/30">
            <AlertCircle size={18} className="text-accent-red shrink-0 mt-0.5" />
            <p className="text-sm text-text-primary">
              Permanently delete{' '}
              <span className="font-semibold">{selectedCamera?.name}</span>? This
              action cannot be undone. All associated recordings and configurations
              will be lost.
            </p>
          </div>
        </div>
      </Modal>
    </div>
  );
}
