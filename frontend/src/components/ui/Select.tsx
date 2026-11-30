import React, { forwardRef } from 'react';
import { clsx } from 'clsx';

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

const Select = forwardRef<HTMLSelectElement, SelectProps>(
  ({ label, error, helperText, id, className, children, ...props }, ref) => {
    const selectId = id ?? (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

    return (
      <div className="flex flex-col gap-1 w-full">
        {label && (
          <label
            htmlFor={selectId}
            className="text-xs font-medium uppercase tracking-widest text-text-muted"
          >
            {label}
          </label>
        )}

        <select
          ref={ref}
          id={selectId}
          className={clsx(
            'w-full rounded-md bg-bg-secondary border text-text-primary text-sm',
            'px-3 py-2',
            'transition-colors duration-150',
            'focus:outline-none focus:border-accent-green/60 focus:ring-2 focus:ring-accent-green/15',
            'disabled:opacity-50 disabled:cursor-not-allowed',
            error
              ? 'border-accent-red/60 focus:border-accent-red/60 focus:ring-accent-red/15'
              : 'border-border',
            className,
          )}
          aria-invalid={!!error}
          aria-describedby={
            error ? `${selectId}-error` : helperText ? `${selectId}-helper` : undefined
          }
          {...props}
        >
          {children}
        </select>

        {error && (
          <p id={`${selectId}-error`} className="text-xs text-accent-red mt-0.5">
            {error}
          </p>
        )}
        {!error && helperText && (
          <p id={`${selectId}-helper`} className="text-xs text-text-muted mt-0.5">
            {helperText}
          </p>
        )}
      </div>
    );
  },
);

Select.displayName = 'Select';

export { Select };
