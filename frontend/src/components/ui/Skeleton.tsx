import React from 'react';
import { clsx } from 'clsx';

export interface SkeletonProps {
  /** Shape variant */
  variant?: 'line' | 'circle' | 'rectangle';
  /** Tailwind width class, e.g. 'w-full', 'w-32' */
  width?: string;
  /** Tailwind height class, e.g. 'h-4', 'h-24' */
  height?: string;
  className?: string;
}

export function Skeleton({ variant = 'line', width, height, className }: SkeletonProps) {
  return (
    <div
      aria-hidden="true"
      className={clsx(
        'animate-pulse bg-bg-hover',
        variant === 'circle' ? 'rounded-full' : 'rounded',
        variant === 'line' && !height && 'h-4',
        variant === 'rectangle' && !height && 'h-24',
        variant === 'circle' && !width && !height && 'h-10 w-10',
        width,
        height,
        className,
      )}
    />
  );
}

// ---- Convenience composites ----

/** A short skeleton text line */
export function SkeletonLine({ className }: { className?: string }) {
  return <Skeleton variant="line" className={clsx('w-full', className)} />;
}

/** A circular avatar placeholder */
export function SkeletonAvatar({ size = 10 }: { size?: number }) {
  return (
    <Skeleton
      variant="circle"
      className={`h-${size} w-${size}`}
    />
  );
}

/** A block/card placeholder */
export function SkeletonCard({ className }: { className?: string }) {
  return (
    <div className={clsx('rounded-xl bg-bg-tertiary border border-border p-4 space-y-3', className)}>
      <Skeleton variant="line" className="w-1/3 h-4" />
      <Skeleton variant="line" className="w-full h-3" />
      <Skeleton variant="line" className="w-5/6 h-3" />
      <Skeleton variant="line" className="w-4/6 h-3" />
    </div>
  );
}
