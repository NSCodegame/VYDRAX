import React from 'react';
import { clsx } from 'clsx';

export type SpinnerSize = 'xs' | 'sm' | 'md' | 'lg' | 'xl';

export interface SpinnerProps {
  size?: SpinnerSize;
  /** Override colour via Tailwind class, e.g. 'text-accent-red'. Defaults to tactical green. */
  color?: string;
  /** Accessible label for screen readers */
  label?: string;
  className?: string;
}

const sizeClasses: Record<SpinnerSize, string> = {
  xs: 'h-3 w-3 border',
  sm: 'h-4 w-4 border',
  md: 'h-6 w-6 border-2',
  lg: 'h-8 w-8 border-2',
  xl: 'h-12 w-12 border-[3px]',
};

export function Spinner({ size = 'md', color = 'border-accent-green', label = 'Loading…', className }: SpinnerProps) {
  return (
    <span role="status" aria-label={label} className={clsx('inline-flex items-center justify-center', className)}>
      <span
        className={clsx(
          'rounded-full border-transparent animate-spin',
          sizeClasses[size],
          // The coloured arc: top border uses the accent colour, rest transparent
          color,
          'border-t-current border-r-transparent border-b-transparent border-l-transparent',
        )}
        aria-hidden="true"
      />
      <span className="sr-only">{label}</span>
    </span>
  );
}

/** Full-screen or container-filling loading overlay */
export function SpinnerOverlay({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="absolute inset-0 flex items-center justify-center bg-bg-primary/60 backdrop-blur-sm z-10">
      <div className="flex flex-col items-center gap-3">
        <Spinner size="lg" />
        <p className="text-xs text-text-muted uppercase tracking-widest">{label}</p>
      </div>
    </div>
  );
}
