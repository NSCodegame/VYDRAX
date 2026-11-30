/**
 * VYDRAX Platform — Application-wide constants
 *
 * Centralises configuration values, pagination defaults, upload limits,
 * and the severity/status arrays used by filter dropdowns.
 */

// ============================================================
// API
// ============================================================

/** Backend API base URL — reads from Vite env var, falls back to localhost. */
export const API_BASE_URL: string =
  (import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_API_BASE_URL ??
  'http://localhost:8000';

/** WebSocket base URL derived from the API base URL. */
export const WS_BASE_URL: string = API_BASE_URL.replace(/^http/, 'ws');

/** Full REST API prefix. */
export const API_PREFIX = '/api' as const;

// ============================================================
// Pagination
// ============================================================

export const DEFAULT_PAGE_SIZE = 20 as const;
export const PAGE_SIZE_OPTIONS = [10, 20, 50, 100] as const;
export const DEFAULT_PAGE = 1 as const;

// ============================================================
// File upload limits
// ============================================================

/** Maximum video upload size: 2 GB in bytes. */
export const MAX_VIDEO_FILE_SIZE_BYTES = 2 * 1024 * 1024 * 1024;

/** Maximum video upload size as a human-readable label. */
export const MAX_VIDEO_FILE_SIZE_LABEL = '2 GB' as const;

/** Accepted video MIME types for the file input. */
export const ACCEPTED_VIDEO_TYPES = [
  'video/mp4',
  'video/x-msvideo',  // .avi
  'video/x-matroska', // .mkv
  'video/quicktime',  // .mov
  'video/x-ms-wmv',   // .wmv
] as const;

/** Accepted video file extensions (for display purposes). */
export const ACCEPTED_VIDEO_EXTENSIONS = [
  '.mp4',
  '.avi',
  '.mkv',
  '.mov',
  '.wmv',
] as const;

/** Maximum image/avatar upload size: 5 MB in bytes. */
export const MAX_IMAGE_FILE_SIZE_BYTES = 5 * 1024 * 1024;

// ============================================================
// Severity filter options
// ============================================================

export const SEVERITY_FILTER_OPTIONS = [
  { value: 'CRITICAL',      label: 'Critical' },
  { value: 'HIGH',          label: 'High' },
  { value: 'MEDIUM',        label: 'Medium' },
  { value: 'LOW',           label: 'Low' },
  { value: 'INFORMATIONAL', label: 'Informational' },
] as const;

/** Plain array of severity level strings — use in <select> or multi-select filters. */
export const SEVERITY_LEVELS = [
  'CRITICAL',
  'HIGH',
  'MEDIUM',
  'LOW',
  'INFORMATIONAL',
] as const;

export type SeverityLevel = (typeof SEVERITY_LEVELS)[number];

// ============================================================
// Status filter options
// ============================================================

export const CAMERA_STATUS_OPTIONS = [
  { value: 'ONLINE',      label: 'Online' },
  { value: 'OFFLINE',     label: 'Offline' },
  { value: 'MAINTENANCE', label: 'Maintenance' },
  { value: 'ERROR',       label: 'Error' },
] as const;

export const CAMERA_STATUSES = [
  'ONLINE',
  'OFFLINE',
  'MAINTENANCE',
  'ERROR',
] as const;

export const INCIDENT_STATUS_OPTIONS = [
  { value: 'PENDING',        label: 'Pending' },
  { value: 'CONFIRMED',      label: 'Confirmed' },
  { value: 'FALSE_POSITIVE', label: 'False Positive' },
  { value: 'UNDER_REVIEW',   label: 'Under Review' },
  { value: 'ESCALATED',      label: 'Escalated' },
  { value: 'RESOLVED',       label: 'Resolved' },
] as const;

export const INCIDENT_STATUSES = [
  'PENDING',
  'CONFIRMED',
  'FALSE_POSITIVE',
  'UNDER_REVIEW',
  'ESCALATED',
  'RESOLVED',
] as const;

export const NOTIFICATION_STATUS_OPTIONS = [
  { value: 'QUEUED',       label: 'Queued' },
  { value: 'SENT',         label: 'Sent' },
  { value: 'DELIVERED',    label: 'Delivered' },
  { value: 'FAILED',       label: 'Failed' },
  { value: 'ACKNOWLEDGED', label: 'Acknowledged' },
] as const;

export const NOTIFICATION_STATUSES = [
  'QUEUED',
  'SENT',
  'DELIVERED',
  'FAILED',
  'ACKNOWLEDGED',
] as const;

// ============================================================
// Incident category filter options
// ============================================================

export const INCIDENT_CATEGORY_OPTIONS = [
  { value: 'INTRUSION',           label: 'Intrusion' },
  { value: 'WEAPON_DETECTED',     label: 'Weapon Detected' },
  { value: 'VIOLENCE',            label: 'Violence' },
  { value: 'FALL_DETECTED',       label: 'Fall Detected' },
  { value: 'FIRE_SMOKE',          label: 'Fire / Smoke' },
  { value: 'SUSPICIOUS_OBJECT',   label: 'Suspicious Object' },
  { value: 'CROWD_ANOMALY',       label: 'Crowd Anomaly' },
  { value: 'LOITERING',           label: 'Loitering' },
  { value: 'UNAUTHORIZED_ACCESS', label: 'Unauthorized Access' },
  { value: 'PERIMETER_BREACH',    label: 'Perimeter Breach' },
  { value: 'OTHER',               label: 'Other' },
] as const;

// ============================================================
// Date range presets (used by analytics / reporting filters)
// ============================================================

export const DATE_RANGE_OPTIONS = [
  { value: '1',  label: 'Last 24 hours' },
  { value: '7',  label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: '90', label: 'Last 90 days' },
] as const;

// ============================================================
// WebSocket reconnect config
// ============================================================

export const WS_RECONNECT_INTERVAL_MS = 3_000 as const;
export const WS_MAX_RECONNECT_ATTEMPTS = 10 as const;

// ============================================================
// Misc UI constants
// ============================================================

export const TOAST_DURATION_MS = 4_000 as const;
export const DEBOUNCE_SEARCH_MS = 300 as const;
export const CONFIDENCE_THRESHOLD_DEFAULT = 0.7 as const;
