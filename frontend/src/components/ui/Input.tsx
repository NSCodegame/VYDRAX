import React, { forwardRef } from 'react';
import { clsx } from 'clsx';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
  /** Render an icon or adornment on the left side */
  startAdornment?: React.ReactNode;
  /** Render an icon or adornment on the right side */
  endAdornment?: React.ReactNode;
}

const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, helperText, startAdornment, endAdornment, id, className, ...props }, ref) => {
    const inputId = id ?? (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

    return (
      <div className="flex flex-col gap-1 w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="text-xs font-medium uppercase tracking-widest text-text-muted"
          >
            {label}
          </label>
        )}

        <div className="relative flex items-center">
          {startAdornment && (
            <span className="absolute left-3 flex items-center text-text-muted pointer-events-none">
              {startAdornment}
            </span>
          )}

          <input
            ref={ref}
            id={inputId}
            className={clsx(
              'w-full rounded-md bg-bg-secondary border text-text-primary text-sm',
              'px-3 py-2 placeholder:text-text-muted',
              'transition-colors duration-150',
              'focus:outline-none focus:border-accent-green/60 focus:ring-2 focus:ring-accent-green/15',
              'disabled:opacity-50 disabled:cursor-not-allowed',
              error
                ? 'border-accent-red/60 focus:border-accent-red/60 focus:ring-accent-red/15'
                : 'border-border',
              startAdornment && 'pl-9',
              endAdornment && 'pr-9',
              className,
            )}
            aria-invalid={!!error}
            aria-describedby={
              error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined
            }
            {...props}
          />

          {endAdornment && (
            <span className="absolute right-3 flex items-center text-text-muted pointer-events-none">
              {endAdornment}
            </span>
          )}
        </div>

        {error && (
          <p id={`${inputId}-error`} className="text-xs text-accent-red mt-0.5">
            {error}
          </p>
        )}
        {!error && helperText && (
          <p id={`${inputId}-helper`} className="text-xs text-text-muted mt-0.5">
            {helperText}
          </p>
        )}
      </div>
    );
  },
);

Input.displayName = 'Input';

export { Input };
