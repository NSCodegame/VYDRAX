import React from 'react';
import { clsx } from 'clsx';

// ---- Severity badges ----

export type SeverityLevel = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'INFORMATIONAL' | 'INFO';

const severityClasses: Record<SeverityLevel, string> = {
  CRITICAL:
    'bg-accent-red/15 text-accent-red border border-accent-red/30',
  HIGH:
    'bg-[rgba(255,107,53,0.15)] text-[#ff6b35] border border-[rgba(255,107,53,0.3)]',
  MEDIUM:
    'bg-accent-amber/15 text-accent-amber border border-accent-amber/30',
  LOW:
    'bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30',
  INFORMATIONAL:
    'bg-[rgba(107,124,255,0.15)] text-[#6b7cff] border border-[rgba(107,124,255,0.3)]',
  INFO:
    'bg-[rgba(107,124,255,0.15)] text-[#6b7cff] border border-[rgba(107,124,255,0.3)]',
};

export interface SeverityBadgeProps {
  severity: SeverityLevel | string;
  className?: string;
}

export function SeverityBadge({ severity, className }: SeverityBadgeProps) {
  const upper = (severity ?? '').toUpperCase() as SeverityLevel;
  const colorClass = severityClasses[upper] ?? 'bg-bg-tertiary text-text-secondary border border-border';

  return (
    <span
      className={clsx(
        'inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold uppercase tracking-wider',
        colorClass,
        className,
      )}
    >
      {severity}
    </span>
  );
}

// ---- Status badges ----

export type StatusVariant =
  | 'online'
  | 'offline'
  | 'pending'
  | 'confirmed'
  | 'false_positive'
  | 'under_review'
  | 'processing'
  | 'completed'
  | 'failed'
  | 'queued'
  | 'sent'
  | 'delivered'
  | 'acknowledged'
  | 'active'
  | 'inactive'
  | 'maintenance'
  | 'error';

const statusClasses: Record<StatusVariant, string> = {
  online:        'bg-accent-green/15 text-accent-green border border-accent-green/30',
  active:        'bg-accent-green/15 text-accent-green border border-accent-green/30',
  completed:     'bg-accent-green/15 text-accent-green border border-accent-green/30',
  delivered:     'bg-accent-green/15 text-accent-green border border-accent-green/30',
  acknowledged:  'bg-accent-green/15 text-accent-green border border-accent-green/30',
  confirmed:     'bg-accent-green/15 text-accent-green border border-accent-green/30',
  offline:       'bg-accent-red/15 text-accent-red border border-accent-red/30',
  failed:        'bg-accent-red/15 text-accent-red border border-accent-red/30',
  error:         'bg-accent-red/15 text-accent-red border border-accent-red/30',
  false_positive:'bg-accent-red/15 text-accent-red border border-accent-red/30',
  pending:       'bg-accent-amber/15 text-accent-amber border border-accent-amber/30',
  queued:        'bg-accent-amber/15 text-accent-amber border border-accent-amber/30',
  maintenance:   'bg-accent-amber/15 text-accent-amber border border-accent-amber/30',
  processing:    'bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30',
  sent:          'bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30',
  under_review:  'bg-accent-cyan/15 text-accent-cyan border border-accent-cyan/30',
  inactive:      'bg-bg-tertiary text-text-muted border border-border',
};

export interface StatusBadgeProps {
  status: StatusVariant | string;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const key = (status ?? '').toLowerCase().replace(/\s+/g, '_') as StatusVariant;
  const colorClass = statusClasses[key] ?? 'bg-bg-tertiary text-text-secondary border border-border';
  const label = status.replace(/_/g, ' ');

  return (
    <span
      className={clsx(
        'inline-flex items-center px-2 py-0.5 rounded text-xs font-medium capitalize',
        colorClass,
        className,
      )}
    >
      {label}
    </span>
  );
}

// ---- Generic Badge ----

export interface BadgeProps {
  children: React.ReactNode;
  variant?: 'default' | 'outline' | 'solid';
  className?: string;
}

export function Badge({ children, variant = 'default', className }: BadgeProps) {
  return (
    <span
      className={clsx(
        'inline-flex items-center px-2 py-0.5 rounded text-xs font-medium',
        variant === 'default' && 'bg-bg-tertiary text-text-secondary border border-border',
        variant === 'outline' && 'bg-transparent text-text-secondary border border-border',
        variant === 'solid' && 'bg-bg-hover text-text-primary',
        className,
      )}
    >
      {children}
    </span>
  );
}
