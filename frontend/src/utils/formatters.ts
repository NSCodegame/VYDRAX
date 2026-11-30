/**
 * VYDRAX Platform — Formatting utilities
 *
 * Uses date-fns for all date/time operations so locale handling and
 * relative-time math are consistent and tree-shakeable.
 */

import {
  format,
  formatDistanceToNow,
  parseISO,
  isValid,
} from 'date-fns';

// ============================================================
// Timestamp formatting
// ============================================================

/**
 * Formats a date/time value.
 *
 * @param date   - ISO string, Date object, or anything parseable by date-fns.
 * @param fmt    - 'full'     → "15 Jan 2025, 14:32"  (default)
 *                 'date'     → "15 Jan 2025"
 *                 'time'     → "14:32"
 *                 'relative' → "2 minutes ago"
 */
export function formatTimestamp(
  date: string | Date | null | undefined,
  fmt: 'full' | 'date' | 'time' | 'relative' = 'full',
): string {
  if (!date) return '—';

  const d = typeof date === 'string' ? parseISO(date) : date;
  if (!isValid(d)) return '—';

  switch (fmt) {
    case 'date':
      return format(d, 'dd MMM yyyy');
    case 'time':
      return format(d, 'HH:mm');
    case 'relative':
      return formatDistanceToNow(d, { addSuffix: true });
    case 'full':
    default:
      return format(d, 'dd MMM yyyy, HH:mm');
  }
}

// ============================================================
// Legacy date helpers — kept for backward compatibility
// (components that import formatDateTime / formatRelative directly)
// ============================================================

/** @deprecated Use formatTimestamp(date, 'full') instead. */
export function formatDateTime(iso: string | undefined): string {
  if (!iso) return '—';
  const d = parseISO(iso);
  if (!isValid(d)) return '—';
  return format(d, 'dd MMM yyyy, HH:mm');
}

/** @deprecated Use formatTimestamp(date, 'relative') instead. */
export function formatRelative(iso: string | undefined): string {
  if (!iso) return '—';
  const d = parseISO(iso);
  if (!isValid(d)) return '—';
  return formatDistanceToNow(d, { addSuffix: true });
}

// ============================================================
// File size
// ============================================================

/**
 * Converts raw byte count to a human-readable string.
 *
 * @example
 *   formatFileSize(0)           // "0 B"
 *   formatFileSize(1536)        // "1.5 KB"
 *   formatFileSize(2097152)     // "2.0 MB"
 */
export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—';
  if (bytes === 0) return '0 B';
  if (bytes < 1_024) return `${bytes} B`;
  if (bytes < 1_048_576) return `${(bytes / 1_024).toFixed(1)} KB`;
  if (bytes < 1_073_741_824) return `${(bytes / 1_048_576).toFixed(1)} MB`;
  return `${(bytes / 1_073_741_824).toFixed(2)} GB`;
}

// ============================================================
// Duration
// ============================================================

/**
 * Formats a duration given in seconds.
 *
 * @example
 *   formatDuration(45)     // "45s"
 *   formatDuration(135)    // "2m 15s"
 *   formatDuration(8100)   // "2h 15m"
 *   formatDuration(90061)  // "1d 1h"
 */
export function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '—';

  const totalSeconds = Math.round(seconds);
  const days = Math.floor(totalSeconds / 86_400);
  const hours = Math.floor((totalSeconds % 86_400) / 3_600);
  const minutes = Math.floor((totalSeconds % 3_600) / 60);
  const secs = totalSeconds % 60;

  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${minutes}m`;
  if (minutes > 0) return `${minutes}m ${secs}s`;
  return `${secs}s`;
}

// ============================================================
// Confidence
// ============================================================

/**
 * Formats a confidence score (0–1 or 0–100) as a percentage string.
 *
 * Values ≤ 1 are treated as fractions (0.873 → "87.3%").
 * Values > 1 are treated as already-percentage (87.3 → "87.3%").
 */
export function formatConfidence(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return 'N/A';
  const pct = value <= 1 ? value * 100 : value;
  return `${pct.toFixed(1)}%`;
}

// ============================================================
// Incident ID
// ============================================================

/**
 * Formats a raw incident UUID/string into the VYDRAX display format.
 *
 * If the string already starts with "VYDRAX-INC-" it is returned as-is.
 * Otherwise the first 8 characters (uppercased) are used:
 *   "abc12345-..." → "VYDRAX-INC-ABC12345"
 */
export function formatIncidentId(id: string | null | undefined): string {
  if (!id) return '—';
  const upper = id.toUpperCase();
  if (upper.startsWith('VYDRAX-INC-')) return upper;
  // Strip hyphens from UUID, take first 8 hex chars
  const hex = id.replace(/-/g, '').slice(0, 8).toUpperCase();
  return `VYDRAX-INC-${hex}`;
}

// ============================================================
// Text utilities
// ============================================================

/**
 * Truncates text to a maximum length, appending "…" if clipped.
 *
 * @example
 *   truncateText("Hello world", 8) // "Hello wo…"
 *   truncateText("Hi", 10)         // "Hi"
 */
export function truncateText(text: string, maxLength: number): string {
  if (!text) return '';
  if (maxLength <= 0) return '';
  if (text.length <= maxLength) return text;
  return `${text.slice(0, maxLength)}…`;
}

// ============================================================
// Role formatting
// ============================================================

/**
 * Converts a snake_case or UPPER_SNAKE_CASE role string to Title Case.
 *
 * @example
 *   formatRole('super_administrator')      // "Super Administrator"
 *   formatRole('SECURITY_ADMINISTRATOR')   // "Security Administrator"
 *   formatRole('Read-only Analyst')        // "Read-Only Analyst"
 */
export function formatRole(role: string | null | undefined): string {
  if (!role) return '—';
  return role
    .replace(/[_-]/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (char) => char.toUpperCase());
}
