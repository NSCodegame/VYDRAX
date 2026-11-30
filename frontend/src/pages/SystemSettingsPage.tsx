/**
 * SystemSettingsPage
 *
 * Grouped platform configuration UI split into four tabs:
 *   General | Notifications | AI Detection | Model Registry
 *
 * Data flow:
 *  - Fetch all settings once via adminApi.getSettings() (array of SystemSetting).
 *  - Track local edits in a flat `draft` map keyed by setting.key.
 *  - On "Save", diff draft against original and call adminApi.updateSettings()
 *    once per changed key.  Masked placeholder fields are excluded from saves.
 *  - Model registry is fetched separately from adminApi.getModelRegistry()
 *    and rendered read-only.
 */

import { useState, useEffect, useMemo, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Save,
  RefreshCw,
  Eye,
  EyeOff,
  Cpu,
  Bell,
  Shield,
  Settings2,
  Database,
  CheckCircle2,
  XCircle,
  AlertTriangle,
} from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Select } from '../components/ui/Select';
import { Badge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';
import { toast } from '../components/ui/Toast';

import { adminApi } from '../services/adminApi';
import type { SystemSetting } from '../types';

// ── Constants ─────────────────────────────────────────────────────────────────

/** Sentinel value shown in masked password / token fields. */
const MASKED_PLACEHOLDER = '••••••••';

/** Setting keys that must be masked by default. */
const MASKED_KEYS = new Set(['smtp_password', 'twilio_auth_token']);

// ── Tab definitions ───────────────────────────────────────────────────────────

type TabId = 'general' | 'notifications' | 'ai' | 'registry';

interface Tab {
  id: TabId;
  label: string;
  icon: React.ReactNode;
}

const TABS: Tab[] = [
  { id: 'general',       label: 'General',       icon: <Settings2 size={15} /> },
  { id: 'notifications', label: 'Notifications',  icon: <Bell size={15} /> },
  { id: 'ai',            label: 'AI Detection',   icon: <Cpu size={15} /> },
  { id: 'registry',      label: 'Model Registry', icon: <Database size={15} /> },
];

// ── Small helpers ─────────────────────────────────────────────────────────────

function labelFor(key: string): string {
  return key
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes === 0) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// ── Toggle switch ─────────────────────────────────────────────────────────────

interface ToggleProps {
  checked: boolean;
  onChange: (v: boolean) => void;
  label?: string;
  helperText?: string;
}

function Toggle({ checked, onChange, label, helperText }: ToggleProps) {
  return (
    <div className="flex items-center justify-between rounded-md border border-border bg-bg-tertiary/40 px-3 py-2.5">
      {(label || helperText) && (
        <div className="mr-4 min-w-0">
          {label && <p className="text-sm font-medium text-text-primary">{label}</p>}
          {helperText && <p className="text-xs text-text-muted mt-0.5">{helperText}</p>}
        </div>
      )}
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={[
          'relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent',
          'transition-colors duration-200 ease-in-out',
          'focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-green/40',
          checked ? 'bg-accent-green/60' : 'bg-bg-hover',
        ].join(' ')}
      >
        <span
          className={[
            'pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow-sm',
            'transform transition-transform duration-200 ease-in-out',
            checked ? 'translate-x-5' : 'translate-x-0',
          ].join(' ')}
        />
      </button>
    </div>
  );
}

// ── Masked text field ─────────────────────────────────────────────────────────

interface MaskedFieldProps {
  settingKey: string;
  draft: Record<string, string>;
  revealed: Set<string>;
  onRevealToggle: (key: string) => void;
  onDraftChange: (key: string, value: string) => void;
  label: string;
  placeholder?: string;
}

function MaskedField({
  settingKey,
  draft,
  revealed,
  onRevealToggle,
  onDraftChange,
  label,
  placeholder,
}: MaskedFieldProps) {
  const isRevealed = revealed.has(settingKey);
  const currentValue = draft[settingKey] ?? '';
  // If the user hasn't touched the field, show the masked placeholder
  const isMaskedPlaceholder = currentValue === '' || currentValue === MASKED_PLACEHOLDER;

  return (
    <div className="flex flex-col gap-1 w-full">
      <label className="text-xs font-medium uppercase tracking-widest text-text-muted">
        {label}
      </label>
      <div className="relative flex items-center">
        <input
          type={isRevealed ? 'text' : 'password'}
          value={isMaskedPlaceholder && !isRevealed ? MASKED_PLACEHOLDER : currentValue}
          onChange={(e) => {
            const v = e.target.value;
            // If user starts typing over the placeholder, clear it first
            const stripped = v.replace(/•/g, '');
            onDraftChange(settingKey, stripped === '' ? '' : v.replace(MASKED_PLACEHOLDER, '').replace(/^•+/, ''));
          }}
          onFocus={() => {
            // Clear placeholder sentinel when user focuses so they can type fresh
            if (isMaskedPlaceholder) {
              onDraftChange(settingKey, '');
            }
          }}
          placeholder={placeholder ?? `Enter ${label.toLowerCase()}`}
          className={[
            'w-full rounded-md bg-bg-secondary border border-border text-text-primary text-sm',
            'px-3 py-2 pr-10 placeholder:text-text-muted',
            'transition-colors duration-150',
            'focus:outline-none focus:border-accent-green/60 focus:ring-2 focus:ring-accent-green/15',
          ].join(' ')}
        />
        <button
          type="button"
          onClick={() => {
            // If currently showing placeholder and user reveals, clear so they see it's empty
            if (!isRevealed && isMaskedPlaceholder) {
              onDraftChange(settingKey, '');
            }
            onRevealToggle(settingKey);
          }}
          className="absolute right-3 text-text-muted hover:text-text-primary transition-colors"
          aria-label={isRevealed ? 'Hide value' : 'Reveal value'}
        >
          {isRevealed ? <EyeOff size={15} /> : <Eye size={15} />}
        </button>
      </div>
      <p className="text-xs text-text-muted mt-0.5">
        Leave blank to keep the existing value.
      </p>
    </div>
  );
}

// ── Section wrapper ───────────────────────────────────────────────────────────

function SettingSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-border bg-bg-secondary overflow-hidden">
      <div className="px-5 py-3 border-b border-border bg-bg-tertiary/40">
        <h3 className="text-sm font-semibold text-text-primary uppercase tracking-wider">
          {title}
        </h3>
      </div>
      <div className="p-5 space-y-5">{children}</div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function SystemSettingsPage() {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<TabId>('general');

  // ── Draft state: key → current edited string value ────────────────────────
  const [draft, setDraft] = useState<Record<string, string>>({});
  // Track which keys have been touched by the user
  const [touched, setTouched] = useState<Set<string>>(new Set());
  // Track which masked fields have been revealed
  const [revealed, setRevealed] = useState<Set<string>>(new Set());

  // ── Fetch all settings ────────────────────────────────────────────────────
  const {
    data: settings,
    isLoading,
    isError,
    refetch,
  } = useQuery<SystemSetting[]>({
    queryKey: ['admin', 'settings'],
    queryFn: () => adminApi.getSettings(),
    staleTime: 60_000,
  });

  // ── Fetch model registry ──────────────────────────────────────────────────
  const {
    data: registryRaw,
    isLoading: registryLoading,
    isError: registryError,
    refetch: registryRefetch,
  } = useQuery({
    queryKey: ['admin', 'modelRegistry'],
    queryFn: () => adminApi.getModelRegistry(),
    staleTime: 120_000,
    enabled: activeTab === 'registry',
  });

  // ── Initialise draft from fetched settings ────────────────────────────────
  useEffect(() => {
    if (!settings) return;
    const initial: Record<string, string> = {};
    for (const s of settings) {
      // Masked fields start empty; a filled-in display is handled per field
      initial[s.key] = MASKED_KEYS.has(s.key) ? '' : (s.value ?? '');
    }
    setDraft(initial);
    setTouched(new Set());
  }, [settings]);

  // ── Helpers ───────────────────────────────────────────────────────────────

  const getVal = useCallback(
    (key: string, fallback = ''): string => draft[key] ?? fallback,
    [draft],
  );

  const setVal = useCallback((key: string, value: string) => {
    setDraft((prev) => ({ ...prev, [key]: value }));
    setTouched((prev) => new Set(prev).add(key));
  }, []);

  const getBool = useCallback(
    (key: string): boolean => {
      const v = (draft[key] ?? '').toLowerCase();
      return v === 'true' || v === '1' || v === 'yes' || v === 'enabled';
    },
    [draft],
  );

  const setBool = useCallback(
    (key: string, value: boolean) => setVal(key, value ? 'true' : 'false'),
    [setVal],
  );

  const toggleReveal = useCallback((key: string) => {
    setRevealed((prev) => {
      const next = new Set(prev);
      next.has(key) ? next.delete(key) : next.add(key);
      return next;
    });
  }, []);

  // ── Save mutation ─────────────────────────────────────────────────────────

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!settings) return;

      // Build a map of original values
      const original: Record<string, string> = {};
      for (const s of settings) {
        original[s.key] = MASKED_KEYS.has(s.key) ? '' : (s.value ?? '');
      }

      // Collect only changed keys; skip masked-but-untouched fields
      const changed: Array<{ key: string; value: string }> = [];
      for (const key of touched) {
        const newVal = draft[key] ?? '';
        // If masked and empty → user didn't change it; skip
        if (MASKED_KEYS.has(key) && newVal === '') continue;
        if (newVal === original[key]) continue;
        changed.push({ key, value: newVal });
      }

      if (changed.length === 0) {
        toast.info('No changes to save.');
        return;
      }

      // Fire one request per changed key (backend expects key/value pairs)
      const results = await Promise.allSettled(
        changed.map(({ key, value }) =>
          adminApi.updateSettings({ key, value }),
        ),
      );

      const failed = results.filter((r) => r.status === 'rejected').length;
      if (failed > 0) {
        throw new Error(`${failed} setting(s) failed to save.`);
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'settings'] });
      setTouched(new Set());
      toast.success('Settings saved successfully.');
    },
    onError: (err: Error) => {
      toast.error(err.message ?? 'Failed to save settings.');
    },
  });

  // ── Derived flags ─────────────────────────────────────────────────────────

  const hasChanges = touched.size > 0;
  const isSaving = saveMutation.isPending;

  // Model registry normalised
  const registryModels = useMemo(() => {
    if (!registryRaw) return [];
    if (Array.isArray(registryRaw)) return registryRaw as ModelEntry[];
    // Backend may return { models: [...] } or similar
    if (typeof registryRaw === 'object' && registryRaw !== null) {
      const obj = registryRaw as Record<string, unknown>;
      const arr = obj['models'] ?? obj['data'] ?? obj['items'];
      if (Array.isArray(arr)) return arr as ModelEntry[];
    }
    return [];
  }, [registryRaw]);

  // ── Render ─────────────────────────────────────────────────────────────────

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[40vh] gap-3">
        <Spinner size="lg" />
        <p className="text-text-muted text-sm">Loading settings…</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-6 flex items-center gap-3 text-accent-red max-w-xl">
        <AlertTriangle size={18} className="shrink-0" />
        <span className="text-sm flex-1">Failed to load system settings.</span>
        <Button variant="danger" size="sm" onClick={() => refetch()}>
          Retry
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* ── Header ──────────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">System Settings</h1>
          <p className="text-text-secondary text-sm mt-1">
            Thresholds, notifications, detection parameters, and retention policies
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => { refetch(); registryRefetch(); }}
            disabled={isLoading || isSaving}
            aria-label="Refresh settings"
          >
            <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} />
            Refresh
          </Button>
          <Button
            variant="primary"
            size="sm"
            loading={isSaving}
            disabled={!hasChanges || isSaving}
            onClick={() => saveMutation.mutate()}
          >
            <Save size={14} />
            Save Changes
          </Button>
        </div>
      </div>

      {/* ── Unsaved-changes indicator ────────────────────────────────────── */}
      {hasChanges && (
        <div className="flex items-center gap-2 rounded-md border border-accent-amber/30 bg-accent-amber/10 px-3 py-2 text-accent-amber text-xs font-medium">
          <AlertTriangle size={13} className="shrink-0" />
          You have unsaved changes.
        </div>
      )}

      {/* ── Tab bar ──────────────────────────────────────────────────────── */}
      <div
        role="tablist"
        className="flex gap-1 rounded-lg border border-border bg-bg-secondary p-1 w-fit"
      >
        {TABS.map((tab) => (
          <button
            key={tab.id}
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={[
              'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium',
              'transition-colors duration-150 whitespace-nowrap',
              activeTab === tab.id
                ? 'bg-accent-green/15 text-accent-green border border-accent-green/30'
                : 'text-text-muted hover:text-text-primary hover:bg-bg-tertiary',
            ].join(' ')}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* ── Tab panels ───────────────────────────────────────────────────── */}

      {/* General ─────────────────────────────────────────────────────────── */}
      {activeTab === 'general' && (
        <div className="space-y-5">
          <SettingSection title="Alert Thresholds">
            <Select
              label="Alert Severity Threshold"
              value={getVal('alert_severity_threshold', 'MEDIUM')}
              onChange={(e) => setVal('alert_severity_threshold', e.target.value)}
              helperText="Incidents below this severity will not trigger active alerts."
            >
              {['INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </Select>
          </SettingSection>

          <SettingSection title="Data Retention">
            <Input
              label="Incident Retention (days)"
              type="number"
              min={1}
              max={3650}
              value={getVal('incident_retention_days', '90')}
              onChange={(e) => setVal('incident_retention_days', e.target.value)}
              helperText="Resolved incidents older than this will be archived."
            />
          </SettingSection>

          <SettingSection title="Demo Mode">
            <Toggle
              checked={getBool('demo_mode')}
              onChange={(v) => setBool('demo_mode', v)}
              label="Demo Mode"
              helperText="Populates the platform with synthetic incidents and camera feeds for demonstration purposes."
            />
          </SettingSection>
        </div>
      )}

      {/* Notifications ───────────────────────────────────────────────────── */}
      {activeTab === 'notifications' && (
        <div className="space-y-5">
          <SettingSection title="Alert Delivery">
            <Input
              label="Notification Cooldown (minutes)"
              type="number"
              min={0}
              max={1440}
              value={getVal('notification_cooldown_minutes', '5')}
              onChange={(e) => setVal('notification_cooldown_minutes', e.target.value)}
              helperText="Minimum time between repeat notifications for the same incident."
            />
            <Input
              label="Notification Email"
              type="email"
              value={getVal('notification_email', '')}
              onChange={(e) => setVal('notification_email', e.target.value)}
              placeholder="alerts@example.com"
            />
            <div className="grid grid-cols-2 gap-4">
              <Toggle
                checked={getBool('email_enabled')}
                onChange={(v) => setBool('email_enabled', v)}
                label="Email Alerts"
                helperText="Send incident alerts via SMTP email."
              />
              <Toggle
                checked={getBool('sms_enabled')}
                onChange={(v) => setBool('sms_enabled', v)}
                label="SMS Alerts"
                helperText="Send incident alerts via Twilio SMS."
              />
            </div>
          </SettingSection>

          <SettingSection title="SMTP Configuration">
            <div className="grid grid-cols-2 gap-4">
              <Input
                label="SMTP Host"
                value={getVal('smtp_host', '')}
                onChange={(e) => setVal('smtp_host', e.target.value)}
                placeholder="smtp.example.com"
              />
              <Input
                label="SMTP Port"
                type="number"
                min={1}
                max={65535}
                value={getVal('smtp_port', '587')}
                onChange={(e) => setVal('smtp_port', e.target.value)}
              />
            </div>
            <Input
              label="SMTP Username"
              value={getVal('smtp_user', '')}
              onChange={(e) => setVal('smtp_user', e.target.value)}
              placeholder="smtp-user@example.com"
            />
            <MaskedField
              settingKey="smtp_password"
              draft={draft}
              revealed={revealed}
              onRevealToggle={toggleReveal}
              onDraftChange={setVal}
              label="SMTP Password"
            />
          </SettingSection>

          <SettingSection title="Twilio SMS Configuration">
            <Input
              label="Twilio Account SID"
              value={getVal('twilio_account_sid', '')}
              onChange={(e) => setVal('twilio_account_sid', e.target.value)}
              placeholder="ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
            />
            <MaskedField
              settingKey="twilio_auth_token"
              draft={draft}
              revealed={revealed}
              onRevealToggle={toggleReveal}
              onDraftChange={setVal}
              label="Twilio Auth Token"
            />
          </SettingSection>
        </div>
      )}

      {/* AI Detection ────────────────────────────────────────────────────── */}
      {activeTab === 'ai' && (
        <div className="space-y-5">
          <SettingSection title="Detection Parameters">
            {/* Confidence threshold slider */}
            <div className="flex flex-col gap-1 w-full">
              <label className="text-xs font-medium uppercase tracking-widest text-text-muted">
                Confidence Threshold
              </label>
              <div className="flex items-center gap-4">
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={parseFloat(getVal('confidence_threshold', '0.5'))}
                  onChange={(e) => setVal('confidence_threshold', e.target.value)}
                  className={[
                    'flex-1 h-2 rounded-lg appearance-none cursor-pointer',
                    'bg-bg-tertiary accent-accent-green',
                    '[&::-webkit-slider-thumb]:appearance-none',
                    '[&::-webkit-slider-thumb]:w-4 [&::-webkit-slider-thumb]:h-4',
                    '[&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-accent-green',
                    '[&::-webkit-slider-thumb]:shadow-sm',
                    '[&::-moz-range-thumb]:w-4 [&::-moz-range-thumb]:h-4',
                    '[&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:bg-accent-green',
                    '[&::-moz-range-thumb]:border-0',
                  ].join(' ')}
                />
                <span className="text-sm font-mono text-accent-green w-10 text-right tabular-nums">
                  {parseFloat(getVal('confidence_threshold', '0.5')).toFixed(2)}
                </span>
              </div>
              <p className="text-xs text-text-muted mt-0.5">
                Detections below this confidence score are discarded.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <Input
                label="Frame Sample Rate"
                type="number"
                min={1}
                max={120}
                value={getVal('frame_sample_rate', '5')}
                onChange={(e) => setVal('frame_sample_rate', e.target.value)}
                helperText="Analyse every Nth frame during video processing."
              />
              <Input
                label="Max Detections per Frame"
                type="number"
                min={1}
                max={500}
                value={getVal('max_detections_per_frame', '50')}
                onChange={(e) => setVal('max_detections_per_frame', e.target.value)}
                helperText="Cap on simultaneous bounding-box detections."
              />
            </div>

            <Select
              label="Detection Sensitivity"
              value={getVal('detection_sensitivity', 'Medium')}
              onChange={(e) => setVal('detection_sensitivity', e.target.value)}
              helperText="Higher sensitivity produces more detections but increases false-positive rate."
            >
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
            </Select>
          </SettingSection>
        </div>
      )}

      {/* Model Registry ──────────────────────────────────────────────────── */}
      {activeTab === 'registry' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-sm text-text-secondary">
              Read-only view of AI models available on this server.
            </p>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => registryRefetch()}
              disabled={registryLoading}
              aria-label="Refresh model registry"
            >
              <RefreshCw size={13} className={registryLoading ? 'animate-spin' : ''} />
              Refresh
            </Button>
          </div>

          {registryError && (
            <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-4 flex items-center gap-3 text-accent-red text-sm">
              <AlertTriangle size={16} className="shrink-0" />
              Failed to load model registry.
            </div>
          )}

          {registryLoading && (
            <div className="flex items-center justify-center py-12">
              <Spinner size="md" />
            </div>
          )}

          {!registryLoading && !registryError && (
            <div className="rounded-xl border border-border bg-bg-secondary overflow-hidden">
              {registryModels.length === 0 ? (
                <div className="flex flex-col items-center gap-2 py-12 text-text-muted">
                  <Database size={28} className="opacity-40" />
                  <p className="text-sm">No models registered.</p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border bg-bg-tertiary/40">
                        <Th>Model Name</Th>
                        <Th>Type</Th>
                        <Th>Status</Th>
                        <Th>File Path</Th>
                        <Th align="right">File Size</Th>
                      </tr>
                    </thead>
                    <tbody>
                      {registryModels.map((model, i) => (
                        <tr
                          key={model.name ?? i}
                          className="border-b border-border/50 hover:bg-bg-tertiary/30 transition-colors"
                        >
                          <Td>
                            <span className="font-medium text-text-primary">{model.name ?? '—'}</span>
                          </Td>
                          <Td>
                            <span className="text-text-secondary">{model.model_type ?? model.type ?? '—'}</span>
                          </Td>
                          <Td>
                            {model.is_loaded || model.status === 'loaded' ? (
                              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-medium bg-accent-green/15 text-accent-green border border-accent-green/30">
                                <CheckCircle2 size={11} />
                                Loaded
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-medium bg-bg-tertiary text-text-muted border border-border">
                                <XCircle size={11} />
                                Not Loaded
                              </span>
                            )}
                          </Td>
                          <Td>
                            <span className="text-xs text-text-muted font-mono truncate max-w-[260px] block" title={model.file_path ?? model.path ?? ''}>
                              {model.file_path ?? model.path ?? '—'}
                            </span>
                          </Td>
                          <Td align="right">
                            <span className="text-xs text-text-muted tabular-nums">
                              {formatBytes(model.file_size ?? model.size ?? 0)}
                            </span>
                          </Td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Summary chips */}
          {!registryLoading && !registryError && registryModels.length > 0 && (
            <div className="flex flex-wrap gap-2">
              <Badge className="border-border text-text-secondary bg-bg-tertiary/40">
                {registryModels.length} model{registryModels.length !== 1 ? 's' : ''} registered
              </Badge>
              <Badge className="border-accent-green/30 text-accent-green bg-accent-green/10">
                {registryModels.filter((m) => m.is_loaded || m.status === 'loaded').length} loaded
              </Badge>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Model registry entry shape (permissive — backend may vary) ─────────────────

interface ModelEntry {
  name?: string;
  type?: string;
  model_type?: string;
  status?: string;
  is_loaded?: boolean;
  is_active?: boolean;
  file_path?: string;
  path?: string;
  file_size?: number;
  size?: number;
  version?: string;
}

// ── Tiny table cell helpers ───────────────────────────────────────────────────

function Th({ children, align = 'left' }: { children: React.ReactNode; align?: 'left' | 'right' }) {
  return (
    <th
      scope="col"
      className={[
        'px-4 py-2.5 text-xs font-semibold uppercase tracking-wider text-text-muted whitespace-nowrap',
        align === 'right' ? 'text-right' : 'text-left',
      ].join(' ')}
    >
      {children}
    </th>
  );
}

function Td({ children, align = 'left' }: { children: React.ReactNode; align?: 'left' | 'right' }) {
  return (
    <td
      className={[
        'px-4 py-3',
        align === 'right' ? 'text-right' : 'text-left',
      ].join(' ')}
    >
      {children}
    </td>
  );
}
