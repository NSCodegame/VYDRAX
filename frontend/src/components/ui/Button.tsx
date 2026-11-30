import React, { forwardRef } from 'react';
import { clsx } from 'clsx';
import { Loader2 } from 'lucide-react';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost' | 'outline';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
}

const variantClasses: Record<NonNullable<ButtonProps['variant']>, string> = {
  primary:
    'bg-accent-green/10 text-accent-green border-accent-green/40 hover:bg-accent-green/20 hover:border-accent-green/60 focus-visible:ring-accent-green/40',
  secondary:
    'bg-bg-tertiary text-text-primary border-border hover:bg-bg-hover hover:border-border/80 focus-visible:ring-border',
  danger:
    'bg-accent-red/10 text-accent-red border-accent-red/40 hover:bg-accent-red/20 hover:border-accent-red/60 focus-visible:ring-accent-red/40',
  ghost:
    'bg-transparent text-text-secondary border-transparent hover:bg-bg-hover hover:text-text-primary focus-visible:ring-border',
  outline:
    'bg-transparent text-text-primary border-border hover:bg-bg-hover hover:border-border focus-visible:ring-border',
};

const sizeClasses: Record<NonNullable<ButtonProps['size']>, string> = {
  sm: 'px-3 py-1.5 text-xs gap-1.5',
  md: 'px-4 py-2 text-sm gap-2',
  lg: 'px-6 py-3 text-base gap-2.5',
};

const spinnerSizes: Record<NonNullable<ButtonProps['size']>, number> = {
  sm: 12,
  md: 14,
  lg: 16,
};

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ children, variant = 'primary', size = 'md', loading = false, disabled, className, ...props }, ref) => {
    const isDisabled = disabled || loading;

    return (
      <button
        ref={ref}
        disabled={isDisabled}
        className={clsx(
          'inline-flex items-center justify-center rounded-md border font-medium',
          'transition-colors duration-150',
          'focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-offset-bg-primary',
          'disabled:opacity-50 disabled:cursor-not-allowed',
          variantClasses[variant],
          sizeClasses[size],
          className,
        )}
        {...props}
      >
        {loading && (
          <Loader2
            size={spinnerSizes[size]}
            className="animate-spin shrink-0"
            aria-hidden="true"
          />
        )}
        {children}
      </button>
    );
  },
);

Button.displayName = 'Button';

export { Button };
