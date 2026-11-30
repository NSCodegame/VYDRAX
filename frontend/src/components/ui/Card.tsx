import React from 'react';
import { clsx } from 'clsx';

export type CardPadding = 'none' | 'sm' | 'md' | 'lg';

export interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: CardPadding;
  /** Hover highlight effect */
  hoverable?: boolean;
}

export interface CardHeaderProps {
  children: React.ReactNode;
  className?: string;
  /** Optional action element rendered on the right (e.g. a button) */
  action?: React.ReactNode;
}

export interface CardBodyProps {
  children: React.ReactNode;
  className?: string;
  padding?: CardPadding;
}

export interface CardFooterProps {
  children: React.ReactNode;
  className?: string;
}

const paddingClasses: Record<CardPadding, string> = {
  none: '',
  sm:   'p-3',
  md:   'p-4',
  lg:   'p-6',
};

function Card({ children, className, padding = 'md', hoverable = false }: CardProps) {
  return (
    <div
      className={clsx(
        'rounded-xl bg-bg-tertiary border border-border',
        'shadow-[0_4px_12px_0_rgba(0,0,0,0.5)]',
        paddingClasses[padding],
        hoverable && [
          'transition-colors duration-150 cursor-pointer',
          'hover:bg-bg-hover hover:border-accent-green/20',
        ],
        className,
      )}
    >
      {children}
    </div>
  );
}

function CardHeader({ children, action, className }: CardHeaderProps) {
  return (
    <div
      className={clsx(
        'flex items-center justify-between gap-2',
        'pb-3 border-b border-border',
        className,
      )}
    >
      <div className="flex-1 min-w-0">{children}</div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

function CardBody({ children, className, padding = 'md' }: CardBodyProps) {
  return (
    <div className={clsx('pt-4', paddingClasses[padding] === '' ? '' : '', className)}>
      {children}
    </div>
  );
}

function CardFooter({ children, className }: CardFooterProps) {
  return (
    <div
      className={clsx(
        'flex items-center justify-end gap-2',
        'pt-3 mt-3 border-t border-border',
        className,
      )}
    >
      {children}
    </div>
  );
}

Card.Header = CardHeader;
Card.Body = CardBody;
Card.Footer = CardFooter;

export { Card, CardHeader, CardBody, CardFooter };
