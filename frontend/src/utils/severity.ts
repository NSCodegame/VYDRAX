/**
 * VYDRAX Platform — Severity & Status colour/style utilities
 *
 * Uses the design-token Tailwind classes defined in tailwind.config.js
 * (accent-red, accent-amber, accent-cyan, accent-green) and falls back
 * to the hex values from the design spec where needed.
 *
 * Design token reference:
 *   --color-accent-green : #00ff9d  (tactical green / ONLINE / resolved)
 *   --color-accent-red   : #ff3b3b  (critical / offline / failed)
 *   --color-accent-amber : #ffb300  (warning / medium / pending)
 *   --color-accent-cyan  : #00d4ff  (informational / processing / sent)
 *   --color-text-secondary: #7a8499 (muted / unknown)
 */

// ============================================================
// Constants — exported for filter dropdowns
// ============================================================

export const SEVERITY_LEVELS = [
  'CRITICAL',
  'HIGH',
  'MEDIUM',
  'LOW',
  'INFORMATIONAL',
] as const;

export type SeverityLevel = (typeof SEVERITY_LEVELS)[number];

export const CAMERA_STATUSES = [
  'ONLINE',
  'OFFLINE',
  'MAINTENANCE',
  'ERROR',
] as const;

export type CameraStatus = (typeof CAMERA_STATUSES)[number];

export const INCIDENT_STATUSES = [
  'PENDING',
  'CONFIRMED',
  'FALSE_POSITIVE',
  'UNDER_REVIEW',
  'ESCALATED',
  'RESOLVED',
] as const;

export type IncidentStatus = (typeof INCIDENT_STATUSES)[number];

export const NOTIFICATION_STATUSES = [
  'QUEUED',
  'SENT',
  'DELIVERED',
  'FAILED',
  'ACKNOWLEDGED',
] as const;

export type NotificationStatus = (typeof NOTIFICATION_STATUSES)[number];

// Combined union for getStatusColor / getStatusBgClass / getStatusTextClass
export type StatusKey =
  | CameraStatus
  | IncidentStatus
  | NotificationStatus
  | string;

// ============================================================
// Severity — hex colours
// ============================================================

/** Returns a hex colour for the given severity level. */
export function getSeverityColor(severity: string): string {
  switch (severity?.toUpperCase()) {
    case 'CRITICAL':
      return '#ff3b3b'; // --color-accent-red
    case 'HIGH':
      return '#ff6b35'; // orange — between red and amber
    case 'MEDIUM':
      return '#ffb300'; // --color-accent-amber
    case 'LOW':
      return '#00d4ff'; // --color-accent-cyan
    case 'INFORMATIONAL':
    case 'INFO':
      return '#6b7cff'; // indigo/blue — informational
    default:
      return '#7a8499'; // --color-text-secondary
  }
}

// ============================================================
// Severity — Tailwind class helpers
// ============================================================

/** Returns a Tailwind background class for the given severity level. */
export function getSeverityBgClass(severity: string): string {
  switch (severity?.toUpperCase()) {
    case 'CRITICAL':
      return 'bg-accent-red/15';
    case 'HIGH':
      return 'bg-[rgba(255,107,53,0.15)]';
    case 'MEDIUM':
      return 'bg-accent-amber/15';
    case 'LOW':
      return 'bg-accent-cyan/15';
    case 'INFORMATIONAL':
    case 'INFO':
      return 'bg-[rgba(107,124,255,0.15)]';
    default:
      return 'bg-bg-tertiary';
  }
}

/** Returns a Tailwind text colour class for the given severity level. */
export function getSeverityTextClass(severity: string): string {
  switch (severity?.toUpperCase()) {
    case 'CRITICAL':
      return 'text-accent-red';
    case 'HIGH':
      return 'text-[#ff6b35]';
    case 'MEDIUM':
      return 'text-accent-amber';
    case 'LOW':
      return 'text-accent-cyan';
    case 'INFORMATIONAL':
    case 'INFO':
      return 'text-[#6b7cff]';
    default:
      return 'text-text-secondary';
  }
}

/** Returns a Tailwind border class for the given severity level. */
export function getSeverityBorderClass(severity: string): string {
  switch (severity?.toUpperCase()) {
    case 'CRITICAL':
      return 'border-accent-red/30';
    case 'HIGH':
      return 'border-[rgba(255,107,53,0.3)]';
    case 'MEDIUM':
      return 'border-accent-amber/30';
    case 'LOW':
      return 'border-accent-cyan/30';
    case 'INFORMATIONAL':
    case 'INFO':
      return 'border-[rgba(107,124,255,0.3)]';
    default:
      return 'border-border';
  }
}

// ============================================================
// Status — hex colours
// ============================================================

/**
 * Returns a hex colour for the given status.
 * Covers camera statuses (ONLINE/OFFLINE/MAINTENANCE/ERROR),
 * incident statuses (PENDING/CONFIRMED/FALSE_POSITIVE/ESCALATED/RESOLVED),
 * and notification statuses (QUEUED/SENT/DELIVERED/FAILED/ACKNOWLEDGED).
 */
export function getStatusColor(status: string): string {
  switch (status?.toUpperCase()) {
    // Green — healthy / resolved / positive
    case 'ONLINE':
    case 'CONFIRMED':
    case 'DELIVERED':
    case 'ACKNOWLEDGED':
    case 'RESOLVED':
    case 'COMPLETED':
    case 'ACTIVE':
      return '#00ff9d'; // --color-accent-green

    // Red — failure / critical / negative
    case 'OFFLINE':
    case 'ERROR':
    case 'FAILED':
    case 'FALSE_POSITIVE':
      return '#ff3b3b'; // --color-accent-red

    // Amber — warning / pending / maintenance
    case 'PENDING':
    case 'QUEUED':
    case 'MAINTENANCE':
    case 'ESCALATED':
      return '#ffb300'; // --color-accent-amber

    // Cyan — in-progress / informational
    case 'SENT':
    case 'PROCESSING':
    case 'UNDER_REVIEW':
      return '#00d4ff'; // --color-accent-cyan

    default:
      return '#7a8499'; // --color-text-secondary
  }
}

// ============================================================
// Status — Tailwind class helpers
// ============================================================

/** Returns a Tailwind background class for the given status. */
export function getStatusBgClass(status: string): string {
  switch (status?.toUpperCase()) {
    case 'ONLINE':
    case 'CONFIRMED':
    case 'DELIVERED':
    case 'ACKNOWLEDGED':
    case 'RESOLVED':
    case 'COMPLETED':
    case 'ACTIVE':
      return 'bg-accent-green/15';

    case 'OFFLINE':
    case 'ERROR':
    case 'FAILED':
    case 'FALSE_POSITIVE':
      return 'bg-accent-red/15';

    case 'PENDING':
    case 'QUEUED':
    case 'MAINTENANCE':
    case 'ESCALATED':
      return 'bg-accent-amber/15';

    case 'SENT':
    case 'PROCESSING':
    case 'UNDER_REVIEW':
      return 'bg-accent-cyan/15';

    default:
      return 'bg-bg-tertiary';
  }
}

/** Returns a Tailwind text colour class for the given status. */
export function getStatusTextClass(status: string): string {
  switch (status?.toUpperCase()) {
    case 'ONLINE':
    case 'CONFIRMED':
    case 'DELIVERED':
    case 'ACKNOWLEDGED':
    case 'RESOLVED':
    case 'COMPLETED':
    case 'ACTIVE':
      return 'text-accent-green';

    case 'OFFLINE':
    case 'ERROR':
    case 'FAILED':
    case 'FALSE_POSITIVE':
      return 'text-accent-red';

    case 'PENDING':
    case 'QUEUED':
    case 'MAINTENANCE':
    case 'ESCALATED':
      return 'text-accent-amber';

    case 'SENT':
    case 'PROCESSING':
    case 'UNDER_REVIEW':
      return 'text-accent-cyan';

    default:
      return 'text-text-secondary';
  }
}

// ============================================================
// Legacy exports — preserved for backward compatibility
// (Badge.tsx and other components already use these)
// ============================================================

export const severityColors: Record<string, string> = {
  CRITICAL: 'text-accent-red bg-accent-red/15 border-accent-red/30',
  HIGH: 'text-[#ff6b35] bg-[rgba(255,107,53,0.15)] border-[rgba(255,107,53,0.3)]',
  MEDIUM: 'text-accent-amber bg-accent-amber/15 border-accent-amber/30',
  LOW: 'text-accent-cyan bg-accent-cyan/15 border-accent-cyan/30',
  INFORMATIONAL: 'text-[#6b7cff] bg-[rgba(107,124,255,0.15)] border-[rgba(107,124,255,0.3)]',
};

export const cameraStatusColors: Record<string, string> = {
  ONLINE: 'text-accent-green bg-accent-green/15',
  OFFLINE: 'text-accent-red bg-accent-red/15',
  MAINTENANCE: 'text-accent-amber bg-accent-amber/15',
  ERROR: 'text-accent-red bg-accent-red/15',
};

export const notificationStatusColors: Record<string, string> = {
  QUEUED: 'text-accent-amber bg-accent-amber/15',
  SENT: 'text-accent-cyan bg-accent-cyan/15',
  DELIVERED: 'text-accent-green bg-accent-green/15',
  FAILED: 'text-accent-red bg-accent-red/15',
  ACKNOWLEDGED: 'text-accent-green bg-accent-green/15',
};

export const verificationColors: Record<string, string> = {
  PENDING: 'text-accent-amber bg-accent-amber/15',
  CONFIRMED: 'text-accent-green bg-accent-green/15',
  FALSE_POSITIVE: 'text-accent-red bg-accent-red/15',
  UNDER_REVIEW: 'text-accent-cyan bg-accent-cyan/15',
};

/** @deprecated Use getSeverityBgClass + getSeverityTextClass + getSeverityBorderClass instead. */
export function severityBadgeClass(severity: string): string {
  return severityColors[severity?.toUpperCase()] ?? severityColors['LOW'];
}

/** Returns a Tailwind dot/indicator background class for the given camera status. */
export function statusDotClass(status: string): string {
  switch (status?.toUpperCase()) {
    case 'ONLINE':
      return 'bg-accent-green';
    case 'OFFLINE':
      return 'bg-accent-red';
    case 'MAINTENANCE':
      return 'bg-accent-amber';
    case 'ERROR':
      return 'bg-accent-red';
    default:
      return 'bg-text-secondary';
  }
}
