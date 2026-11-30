/**
 * Toast.tsx — VYDRAX notification toasts
 *
 * Thin wrappers around react-hot-toast that apply the VYDRAX dark-navy
 * design tokens. Import `toast` helpers from here instead of directly
 * from 'react-hot-toast' to get consistent styling.
 *
 * Usage:
 *   import { toast, Toaster } from '@/components/ui/Toast';
 *   toast.success('Incident resolved');
 *   toast.error('Failed to connect');
 *
 *   // Place <Toaster /> once in your app root (AppLayout or App.tsx).
 */

import React from 'react';
import {
  toast as hotToast,
  Toaster as HotToaster,
  ToastOptions,
} from 'react-hot-toast';
import { CheckCircle, XCircle, AlertTriangle, Info, X } from 'lucide-react';

// ---- Shared style ----

const baseStyle: React.CSSProperties = {
  background: 'var(--color-bg-secondary)',
  border: '1px solid var(--color-border)',
  color: 'var(--color-text-primary)',
  borderRadius: '0.75rem',
  fontSize: '0.875rem',
  padding: '0.75rem 1rem',
  boxShadow: '0 8px 24px 0 rgba(0,0,0,0.6)',
  maxWidth: '360px',
  display: 'flex',
  alignItems: 'flex-start',
  gap: '0.625rem',
};

// ---- Toaster component (place once in app root) ----

export function Toaster() {
  return (
    <HotToaster
      position="top-right"
      gutter={8}
      toastOptions={{
        duration: 4000,
        style: baseStyle,
      }}
    />
  );
}

// ---- Typed toast helpers ----

export interface ToastContentProps {
  message: string;
  description?: string;
}

function ToastContent({
  icon,
  message,
  description,
  id,
}: ToastContentProps & { icon: React.ReactNode; id: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.625rem', flex: 1 }}>
      <span style={{ flexShrink: 0, marginTop: 1 }}>{icon}</span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <p style={{ margin: 0, fontWeight: 500 }}>{message}</p>
        {description && (
          <p style={{ margin: '2px 0 0', fontSize: '0.75rem', color: 'var(--color-text-secondary)' }}>
            {description}
          </p>
        )}
      </div>
      <button
        onClick={() => hotToast.dismiss(id)}
        style={{
          flexShrink: 0,
          background: 'none',
          border: 'none',
          cursor: 'pointer',
          color: 'var(--color-text-muted)',
          padding: 2,
          marginTop: 1,
        }}
        aria-label="Dismiss notification"
      >
        <X size={14} />
      </button>
    </div>
  );
}

function success(message: string, options?: ToastOptions & { description?: string }) {
  const { description, ...toastOpts } = options ?? {};
  return hotToast.custom(
    (t) => (
      <ToastContent
        id={t.id}
        icon={<CheckCircle size={16} color="var(--color-accent-green)" />}
        message={message}
        description={description}
      />
    ),
    {
      style: { ...baseStyle, borderColor: 'rgba(0,255,157,0.25)' },
      ...toastOpts,
    },
  );
}

function error(message: string, options?: ToastOptions & { description?: string }) {
  const { description, ...toastOpts } = options ?? {};
  return hotToast.custom(
    (t) => (
      <ToastContent
        id={t.id}
        icon={<XCircle size={16} color="var(--color-accent-red)" />}
        message={message}
        description={description}
      />
    ),
    {
      style: { ...baseStyle, borderColor: 'rgba(255,59,59,0.25)' },
      duration: 5000,
      ...toastOpts,
    },
  );
}

function warning(message: string, options?: ToastOptions & { description?: string }) {
  const { description, ...toastOpts } = options ?? {};
  return hotToast.custom(
    (t) => (
      <ToastContent
        id={t.id}
        icon={<AlertTriangle size={16} color="var(--color-accent-amber)" />}
        message={message}
        description={description}
      />
    ),
    {
      style: { ...baseStyle, borderColor: 'rgba(255,179,0,0.25)' },
      ...toastOpts,
    },
  );
}

function info(message: string, options?: ToastOptions & { description?: string }) {
  const { description, ...toastOpts } = options ?? {};
  return hotToast.custom(
    (t) => (
      <ToastContent
        id={t.id}
        icon={<Info size={16} color="var(--color-accent-cyan)" />}
        message={message}
        description={description}
      />
    ),
    {
      style: { ...baseStyle, borderColor: 'rgba(0,212,255,0.25)' },
      ...toastOpts,
    },
  );
}

/** VYDRAX-styled toast API — drop-in replacement for react-hot-toast */
export const toast = {
  success,
  error,
  warning,
  info,
  /** Dismiss a specific toast or all if no id given */
  dismiss: hotToast.dismiss,
  /** Promise helper from react-hot-toast */
  promise: hotToast.promise,
};
