/**
 * OrganisationManagementPage
 *
 * Combines two concerns:
 *  1. Organisation profile editing — reads/writes via adminApi settings.
 *  2. Location management — full CRUD via locationsApi (from camerasApi.ts).
 *
 * Features:
 *  - Organisation profile form: name, description, address, contact email,
 *    phone, website.  Saved via adminApi.updateSettings(). Save confirmation
 *    toast on success.
 *  - Location table: name, address, lat/lng, camera count, Edit / Delete
 *    action buttons.
 *  - Add Location modal with name, description, address, latitude, longitude.
 *  - Edit Location modal pre-populated from the selected row.
 *  - Delete confirmation dialog — warns when the location has cameras attached.
 *  - All mutations invalidate the relevant queries and show toasts.
 *  - Dark-navy design tokens throughout.
 */

import { useState, useCallback, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Building2,
  MapPin,
  Plus,
  Pencil,
  Trash2,
  RefreshCw,
  AlertTriangle,
  Camera,
  Globe,
  Phone,
  Mail,
  Save,
} from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Textarea } from '../components/ui/Textarea';
import { Modal } from '../components/ui/Modal';
import { Table } from '../components/ui/Table';
import type { TableColumn } from '../components/ui/Table';
import { Card } from '../components/ui/Card';
import { toast } from '../components/ui/Toast';

import { adminApi } from '../services/adminApi';
import { locationsApi } from '../services/camerasApi';

import type {
  Location,
  LocationCreate,
  LocationUpdate,
  SystemSetting,
} from '../types';

// ── Helpers ───────────────────────────────────────────────────────────────────

function coord(val: number | null | undefined): string {
  if (val == null || !Number.isFinite(val)) return '—';
  return val.toFixed(5);
}

/** Extract a setting value by key; return '' when not found. */
function settingValue(settings: SystemSetting[], key: string): string {
  return settings.find((s) => s.key === key)?.value ?? '';
}

// ── Org Profile ───────────────────────────────────────────────────────────────

interface OrgProfileState {
  name: string;
  description: string;
  address: string;
  email: string;
  phone: string;
  website: string;
}

type OrgProfileErrors = Partial<Record<keyof OrgProfileState, string>>;

function emptyOrgProfile(): OrgProfileState {
  return { name: '', description: '', address: '', email: '', phone: '', website: '' };
}

function validateOrgProfile(form: OrgProfileState): OrgProfileErrors {
  const errors: OrgProfileErrors = {};
  if (!form.name.trim()) errors.name = 'Organisation name is required.';
  if (form.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
    errors.email = 'Enter a valid email address.';
  }
  if (form.website && !/^https?:\/\/.+/.test(form.website.trim())) {
    errors.website = 'Website must start with http:// or https://';
  }
  return errors;
}

// ── Location Form ─────────────────────────────────────────────────────────────

interface LocationFormState {
  name: string;
  description: string;
  address: string;
  latitude: string;
  longitude: string;
}

type LocationFormErrors = Partial<Record<keyof LocationFormState, string>>;

function emptyLocationForm(): LocationFormState {
  return { name: '', description: '', address: '', latitude: '', longitude: '' };
}

function locationFormFromRecord(loc: Location): LocationFormState {
  return {
    name: loc.name,
    description: loc.description ?? '',
    address: loc.address ?? '',
    latitude: loc.latitude != null ? String(loc.latitude) : '',
    longitude: loc.longitude != null ? String(loc.longitude) : '',
  };
}

function validateLocationForm(form: LocationFormState): LocationFormErrors {
  const errors: LocationFormErrors = {};
  if (!form.name.trim()) errors.name = 'Location name is required.';
  if (form.latitude !== '') {
    const v = parseFloat(form.latitude);
    if (isNaN(v) || v < -90 || v > 90) errors.latitude = 'Latitude must be between -90 and 90.';
  }
  if (form.longitude !== '') {
    const v = parseFloat(form.longitude);
    if (isNaN(v) || v < -180 || v > 180) errors.longitude = 'Longitude must be between -180 and 180.';
  }
  return errors;
}

function buildLocationCreate(form: LocationFormState): LocationCreate {
  const payload: LocationCreate = { name: form.name.trim() };
  if (form.description.trim()) payload.description = form.description.trim();
  if (form.address.trim()) payload.address = form.address.trim();
  if (form.latitude !== '') payload.latitude = parseFloat(form.latitude);
  if (form.longitude !== '') payload.longitude = parseFloat(form.longitude);
  return payload;
}

function buildLocationUpdate(form: LocationFormState): LocationUpdate {
  const payload: LocationUpdate = { name: form.name.trim() };
  payload.description = form.description.trim() || undefined;
  payload.address = form.address.trim() || undefined;
  payload.latitude = form.latitude !== '' ? parseFloat(form.latitude) : undefined;
  payload.longitude = form.longitude !== '' ? parseFloat(form.longitude) : undefined;
  return payload;
}

// ── Location Form sub-component ───────────────────────────────────────────────

interface LocationFormProps {
  form: LocationFormState;
  errors: LocationFormErrors;
  onChange: (patch: Partial<LocationFormState>) => void;
  autoFocus?: boolean;
}

function LocationForm({ form, errors, onChange, autoFocus }: LocationFormProps) {
  return (
    <div className="space-y-4">
      <Input
        label="Name *"
        value={form.name}
        onChange={(e) => onChange({ name: e.target.value })}
        placeholder="Main Campus Entrance"
        error={errors.name}
        autoFocus={autoFocus}
      />
      <Textarea
        label="Description"
        value={form.description}
        onChange={(e) => onChange({ description: e.target.value })}
        placeholder="Optional description of this location…"
        rows={2}
      />
      <Input
        label="Address"
        value={form.address}
        onChange={(e) => onChange({ address: e.target.value })}
        placeholder="123 Security Ave, Building A"
      />
      <div className="grid grid-cols-2 gap-4">
        <Input
          label="Latitude"
          type="number"
          step="any"
          value={form.latitude}
          onChange={(e) => onChange({ latitude: e.target.value })}
          placeholder="-33.86785"
          error={errors.latitude}
          helperText="-90 to 90"
        />
        <Input
          label="Longitude"
          type="number"
          step="any"
          value={form.longitude}
          onChange={(e) => onChange({ longitude: e.target.value })}
          placeholder="151.20732"
          error={errors.longitude}
          helperText="-180 to 180"
        />
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function OrganisationManagementPage() {
  const queryClient = useQueryClient();

  // ── Org Profile ─────────────────────────────────────────────────────────
  const [orgForm, setOrgForm] = useState<OrgProfileState>(emptyOrgProfile());
  const [orgErrors, setOrgErrors] = useState<OrgProfileErrors>({});
  const [orgDirty, setOrgDirty] = useState(false);

  const { data: settings = [], isLoading: settingsLoading } = useQuery<SystemSetting[]>({
    queryKey: ['admin', 'settings'],
    queryFn: () => adminApi.getSettings(),
    staleTime: 60_000,
  });

  // Populate form once settings load
  useEffect(() => {
    if (settings.length === 0) return;
    setOrgForm({
      name: settingValue(settings, 'org_name'),
      description: settingValue(settings, 'org_description'),
      address: settingValue(settings, 'org_address'),
      email: settingValue(settings, 'org_email'),
      phone: settingValue(settings, 'org_phone'),
      website: settingValue(settings, 'org_website'),
    });
    setOrgDirty(false);
  }, [settings]);

  const saveOrgMutation = useMutation({
    mutationFn: (data: Record<string, string>) => adminApi.updateSettings(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'settings'] });
      toast.success('Organisation profile saved.');
      setOrgDirty(false);
    },
    onError: () => toast.error('Failed to save organisation profile.'),
  });

  function handleOrgChange(patch: Partial<OrgProfileState>) {
    setOrgForm((prev) => ({ ...prev, ...patch }));
    setOrgDirty(true);
    // Clear individual field error on change
    const key = Object.keys(patch)[0] as keyof OrgProfileState;
    if (key && orgErrors[key]) {
      setOrgErrors((prev) => ({ ...prev, [key]: undefined }));
    }
  }

  function handleOrgSave() {
    const errors = validateOrgProfile(orgForm);
    setOrgErrors(errors);
    if (Object.keys(errors).length) return;

    const payload: Record<string, string> = {
      org_name: orgForm.name.trim(),
      org_description: orgForm.description.trim(),
      org_address: orgForm.address.trim(),
      org_email: orgForm.email.trim(),
      org_phone: orgForm.phone.trim(),
      org_website: orgForm.website.trim(),
    };
    saveOrgMutation.mutate(payload);
  }

  // ── Locations ────────────────────────────────────────────────────────────

  const {
    data: locationsData,
    isLoading: locationsLoading,
    isError: locationsError,
    refetch: refetchLocations,
  } = useQuery({
    queryKey: ['locations'],
    queryFn: () => locationsApi.list(),
    staleTime: 30_000,
  });

  const locations: Location[] = (locationsData as { locations?: Location[] })?.locations ?? [];

  // Camera counts per location — fetched lazily per location id
  // We store them in a map; we kick off fetches once locations are loaded.
  const [cameraCounts, setCameraCounts] = useState<Record<string, number>>({});

  useEffect(() => {
    if (!locations.length) return;

    let cancelled = false;
    const counts: Record<string, number> = {};

    Promise.all(
      locations.map((loc) =>
        locationsApi
          .cameras(loc.id)
          .then((data: unknown) => {
            const list = (data as { cameras?: unknown[] })?.cameras ?? (Array.isArray(data) ? data : []);
            if (!cancelled) counts[loc.id] = list.length;
          })
          .catch(() => {
            if (!cancelled) counts[loc.id] = 0;
          }),
      ),
    ).then(() => {
      if (!cancelled) setCameraCounts({ ...counts });
    });

    return () => {
      cancelled = true;
    };
  }, [locations]);

  // ── Location modals ──────────────────────────────────────────────────────

  type LocationModal = 'add' | 'edit' | 'delete' | null;
  const [locationModal, setLocationModal] = useState<LocationModal>(null);
  const [selectedLocation, setSelectedLocation] = useState<Location | null>(null);
  const [locationForm, setLocationForm] = useState<LocationFormState>(emptyLocationForm());
  const [locationFormErrors, setLocationFormErrors] = useState<LocationFormErrors>({});

  function closeLocationModal() {
    setLocationModal(null);
    setSelectedLocation(null);
    setLocationFormErrors({});
  }

  const openAdd = useCallback(() => {
    setLocationForm(emptyLocationForm());
    setLocationFormErrors({});
    setSelectedLocation(null);
    setLocationModal('add');
  }, []);

  const openEdit = useCallback((loc: Location) => {
    setLocationForm(locationFormFromRecord(loc));
    setLocationFormErrors({});
    setSelectedLocation(loc);
    setLocationModal('edit');
  }, []);

  const openDelete = useCallback((loc: Location) => {
    setSelectedLocation(loc);
    setLocationModal('delete');
  }, []);

  // ── Location mutations ───────────────────────────────────────────────────

  const createLocationMutation = useMutation({
    mutationFn: (data: LocationCreate) => locationsApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['locations'] });
      toast.success('Location added.');
      closeLocationModal();
    },
    onError: () => toast.error('Failed to add location.'),
  });

  const updateLocationMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: LocationUpdate }) =>
      locationsApi.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['locations'] });
      toast.success('Location updated.');
      closeLocationModal();
    },
    onError: () => toast.error('Failed to update location.'),
  });

  const deleteLocationMutation = useMutation({
    mutationFn: (id: string) => locationsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['locations'] });
      toast.success('Location deleted.');
      closeLocationModal();
    },
    onError: () => toast.error('Failed to delete location.'),
  });

  function handleLocationFormSave() {
    const errors = validateLocationForm(locationForm);
    setLocationFormErrors(errors);
    if (Object.keys(errors).length) return;

    if (locationModal === 'add') {
      createLocationMutation.mutate(buildLocationCreate(locationForm));
    } else if (locationModal === 'edit' && selectedLocation) {
      updateLocationMutation.mutate({
        id: selectedLocation.id,
        data: buildLocationUpdate(locationForm),
      });
    }
  }

  function handleDeleteConfirm() {
    if (!selectedLocation) return;
    deleteLocationMutation.mutate(selectedLocation.id);
  }

  const isMutatingLocation =
    createLocationMutation.isPending ||
    updateLocationMutation.isPending ||
    deleteLocationMutation.isPending;

  // ── Location table columns ───────────────────────────────────────────────

  const locationColumns: TableColumn<Location>[] = [
    {
      key: 'name',
      header: 'Name',
      sortable: true,
      render: (loc) => (
        <div className="min-w-0">
          <p className="text-sm font-medium text-text-primary truncate">{loc.name}</p>
          {loc.description && (
            <p className="text-xs text-text-muted truncate mt-0.5">{loc.description}</p>
          )}
        </div>
      ),
    },
    {
      key: 'address',
      header: 'Address',
      render: (loc) => (
        <span className="text-sm text-text-secondary">
          {loc.address ?? <span className="text-text-muted italic">—</span>}
        </span>
      ),
    },
    {
      key: 'coords',
      header: 'Lat / Lng',
      headerClassName: 'whitespace-nowrap',
      render: (loc) => (
        <span className="text-xs text-text-muted font-mono whitespace-nowrap">
          {loc.latitude != null || loc.longitude != null
            ? `${coord(loc.latitude)}, ${coord(loc.longitude)}`
            : '—'}
        </span>
      ),
    },
    {
      key: 'cameras',
      header: 'Cameras',
      headerClassName: 'text-center',
      cellClassName: 'text-center',
      render: (loc) => {
        const count = cameraCounts[loc.id];
        return (
          <span
            className={[
              'inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold',
              count
                ? 'bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30'
                : 'bg-bg-tertiary text-text-muted border border-border',
            ].join(' ')}
          >
            <Camera size={10} />
            {count ?? '…'}
          </span>
        );
      },
    },
    {
      key: 'is_active',
      header: 'Status',
      render: (loc) => (
        <span
          className={[
            'inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold border',
            loc.is_active
              ? 'bg-accent-green/10 text-accent-green border-accent-green/30'
              : 'bg-bg-tertiary text-text-muted border-border',
          ].join(' ')}
        >
          {loc.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: '',
      cellClassName: 'text-right',
      headerClassName: 'text-right',
      render: (loc) => (
        <div className="flex items-center justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={(e) => { e.stopPropagation(); openEdit(loc); }}
            aria-label={`Edit ${loc.name}`}
          >
            <Pencil size={13} />
            Edit
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={(e) => { e.stopPropagation(); openDelete(loc); }}
            className="text-accent-red hover:text-accent-red hover:bg-accent-red/10"
            aria-label={`Delete ${loc.name}`}
          >
            <Trash2 size={13} />
            Delete
          </Button>
        </div>
      ),
    },
  ];

  // ── Render ────────────────────────────────────────────────────────────────

  const selectedCameraCount =
    selectedLocation != null ? (cameraCounts[selectedLocation.id] ?? 0) : 0;

  return (
    <div className="space-y-8">

      {/* ── Page header ─────────────────────────────────────────────────── */}
      <div>
        <h1 className="text-2xl font-bold text-text-primary">Organisation Management</h1>
        <p className="text-text-secondary text-sm mt-1">
          Manage your organisation profile and monitor surveillance locations.
        </p>
      </div>

      {/* ═══════════════════════════════════════════════════════════════════ */}
      {/* Section 1 — Organisation Profile                                   */}
      {/* ═══════════════════════════════════════════════════════════════════ */}
      <Card padding="none">
        {/* Card header */}
        <div className="flex items-center justify-between gap-3 px-5 py-4 border-b border-border">
          <div className="flex items-center gap-2">
            <div className="rounded-md bg-accent-green/10 border border-accent-green/20 p-1.5">
              <Building2 size={16} className="text-accent-green" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-text-primary">Organisation Profile</h2>
              <p className="text-xs text-text-muted">Basic identity and contact information.</p>
            </div>
          </div>
          <Button
            variant="primary"
            size="sm"
            loading={saveOrgMutation.isPending}
            disabled={!orgDirty || settingsLoading}
            onClick={handleOrgSave}
          >
            <Save size={13} />
            Save Changes
          </Button>
        </div>

        {/* Card body */}
        <div className="px-5 py-5 space-y-5">
          {/* Row 1 — name + description */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <Input
              label="Organisation Name *"
              value={orgForm.name}
              onChange={(e) => handleOrgChange({ name: e.target.value })}
              placeholder="VYDRAX Demo Operations"
              error={orgErrors.name}
              disabled={settingsLoading}
            />
            <Input
              label="Website"
              value={orgForm.website}
              onChange={(e) => handleOrgChange({ website: e.target.value })}
              placeholder="https://example.com"
              error={orgErrors.website}
              disabled={settingsLoading}
              startAdornment={<Globe size={13} />}
            />
          </div>

          <Textarea
            label="Description"
            value={orgForm.description}
            onChange={(e) => handleOrgChange({ description: e.target.value })}
            placeholder="Short description of the organisation…"
            rows={2}
            disabled={settingsLoading}
          />

          {/* Row 2 — address */}
          <Input
            label="Address"
            value={orgForm.address}
            onChange={(e) => handleOrgChange({ address: e.target.value })}
            placeholder="1 Security Blvd, Suite 100, Sydney NSW 2000"
            disabled={settingsLoading}
            startAdornment={<MapPin size={13} />}
          />

          {/* Row 3 — email + phone */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <Input
              label="Contact Email"
              type="email"
              value={orgForm.email}
              onChange={(e) => handleOrgChange({ email: e.target.value })}
              placeholder="ops@example.com"
              error={orgErrors.email}
              disabled={settingsLoading}
              startAdornment={<Mail size={13} />}
            />
            <Input
              label="Contact Phone"
              type="tel"
              value={orgForm.phone}
              onChange={(e) => handleOrgChange({ phone: e.target.value })}
              placeholder="+61 2 1234 5678"
              disabled={settingsLoading}
              startAdornment={<Phone size={13} />}
            />
          </div>

          {/* Unsaved changes indicator */}
          {orgDirty && !saveOrgMutation.isPending && (
            <p className="text-xs text-accent-amber flex items-center gap-1.5">
              <AlertTriangle size={12} />
              You have unsaved changes.
            </p>
          )}
        </div>
      </Card>

      {/* ═══════════════════════════════════════════════════════════════════ */}
      {/* Section 2 — Locations                                              */}
      {/* ═══════════════════════════════════════════════════════════════════ */}
      <Card padding="none">
        {/* Card header */}
        <div className="flex items-center justify-between gap-3 px-5 py-4 border-b border-border">
          <div className="flex items-center gap-2">
            <div className="rounded-md bg-accent-cyan/10 border border-accent-cyan/20 p-1.5">
              <MapPin size={16} className="text-accent-cyan" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-text-primary">Locations</h2>
              <p className="text-xs text-text-muted">
                Physical sites monitored by this organisation.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => refetchLocations()}
              disabled={locationsLoading}
              aria-label="Refresh locations"
            >
              <RefreshCw size={13} className={locationsLoading ? 'animate-spin' : ''} />
              Refresh
            </Button>
            <Button variant="primary" size="sm" onClick={openAdd}>
              <Plus size={13} />
              Add Location
            </Button>
          </div>
        </div>

        {/* Summary chips */}
        {!locationsLoading && locations.length > 0 && (
          <div className="flex flex-wrap gap-2 px-5 py-3 border-b border-border/40">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border border-border text-text-secondary bg-bg-tertiary/40">
              {locations.length} location{locations.length !== 1 ? 's' : ''}
            </span>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border border-accent-green/30 text-accent-green bg-accent-green/10">
              {locations.filter((l) => l.is_active).length} active
            </span>
          </div>
        )}

        {/* Error state */}
        {locationsError && !locationsLoading && (
          <div className="m-5 rounded-lg border border-accent-red/30 bg-accent-red/10 p-4 flex items-center gap-3 text-accent-red">
            <AlertTriangle size={16} className="shrink-0" />
            <span className="text-sm">Failed to load locations. Check your connection.</span>
            <Button variant="danger" size="sm" onClick={() => refetchLocations()} className="ml-auto">
              Retry
            </Button>
          </div>
        )}

        {/* Table */}
        {!locationsError && (
          <Table<Location>
            columns={locationColumns}
            data={locations}
            loading={locationsLoading}
            loadingRows={4}
            rowKey={(loc) => loc.id}
            emptyState={
              <div className="flex flex-col items-center gap-2 py-4 text-text-muted">
                <MapPin size={28} className="opacity-40" />
                <span className="text-sm">No locations yet. Add your first location above.</span>
              </div>
            }
          />
        )}
      </Card>

      {/* ── Add / Edit Location modal ──────────────────────────────────── */}
      <Modal
        open={locationModal === 'add' || locationModal === 'edit'}
        onClose={closeLocationModal}
        title={locationModal === 'add' ? 'Add Location' : 'Edit Location'}
        description={
          locationModal === 'add'
            ? 'Register a new physical site for surveillance coverage.'
            : 'Update the details of this surveillance location.'
        }
        size="md"
        disableBackdropClose={isMutatingLocation}
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={closeLocationModal}
              disabled={isMutatingLocation}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={isMutatingLocation}
              onClick={handleLocationFormSave}
            >
              {locationModal === 'add' ? 'Add Location' : 'Save Changes'}
            </Button>
          </>
        }
      >
        <LocationForm
          form={locationForm}
          errors={locationFormErrors}
          onChange={(patch) => {
            setLocationForm((prev) => ({ ...prev, ...patch }));
            const key = Object.keys(patch)[0] as keyof LocationFormState;
            if (key && locationFormErrors[key]) {
              setLocationFormErrors((prev) => ({ ...prev, [key]: undefined }));
            }
          }}
          autoFocus={locationModal === 'add'}
        />
      </Modal>

      {/* ── Delete Location confirmation ───────────────────────────────── */}
      <Modal
        open={locationModal === 'delete'}
        onClose={closeLocationModal}
        title="Delete Location"
        size="sm"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={closeLocationModal}
              disabled={isMutatingLocation}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              loading={isMutatingLocation}
              onClick={handleDeleteConfirm}
            >
              Delete Location
            </Button>
          </>
        }
      >
        <div className="flex gap-3 items-start">
          <div className="shrink-0 mt-0.5 rounded-full bg-accent-red/10 border border-accent-red/30 p-2">
            <Trash2 size={18} className="text-accent-red" />
          </div>
          <div className="space-y-2">
            <p className="text-sm text-text-primary">
              Delete{' '}
              <span className="font-semibold">{selectedLocation?.name}</span>?
            </p>
            <p className="text-xs text-text-muted">
              This action cannot be undone.
            </p>

            {/* Camera warning */}
            {selectedCameraCount > 0 && (
              <div className="flex items-start gap-2 rounded-md border border-accent-amber/40 bg-accent-amber/10 px-3 py-2.5 text-xs text-accent-amber">
                <AlertTriangle size={14} className="shrink-0 mt-0.5" />
                <span>
                  This location has{' '}
                  <strong>{selectedCameraCount}</strong>{' '}
                  camera{selectedCameraCount !== 1 ? 's' : ''} attached. Deleting the
                  location may orphan those cameras.
                </span>
              </div>
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
