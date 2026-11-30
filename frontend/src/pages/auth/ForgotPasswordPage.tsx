/**
 * VYDRAX ForgotPasswordPage
 *
 * Rendered as <Outlet /> inside AuthLayout — no layout wrapper here.
 * Calls authApi.forgotPassword(email) and shows a confirmation message on success.
 */

import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Mail, ArrowLeft, CheckCircle } from 'lucide-react';
import { authApi } from '@/services/authApi';
import { Button, Input } from '@/components/ui';

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      await authApi.forgotPassword(email);
      setSubmitted(true);
    } catch (err: unknown) {
      const message =
        err instanceof Error
          ? err.message
          : 'Something went wrong. Please try again.';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }

  /* ── Success state ──────────────────────────────────────────────────────── */

  if (submitted) {
    return (
      <div className="flex flex-col items-center gap-5 py-2 text-center">
        {/* Icon */}
        <div
          className="flex items-center justify-center w-14 h-14 rounded-full"
          style={{
            backgroundColor: 'rgba(0,255,157,0.10)',
            border: '1px solid rgba(0,255,157,0.25)',
          }}
        >
          <CheckCircle size={26} style={{ color: 'var(--color-accent-green)' }} strokeWidth={1.75} />
        </div>

        {/* Message */}
        <div>
          <h2 className="text-lg font-semibold text-text-primary">Check your email</h2>
          <p className="text-sm text-text-secondary mt-2 leading-relaxed">
            If an account exists for{' '}
            <span className="text-text-primary font-medium">{email}</span>, a reset link has been
            sent.
          </p>
          <p className="text-xs text-text-muted mt-1">
            Didn't receive it? Check your spam folder.
          </p>
        </div>

        {/* Back to login */}
        <Link
          to="/login"
          className="inline-flex items-center gap-1.5 text-sm text-text-muted hover:text-accent-green transition-colors mt-1"
        >
          <ArrowLeft size={14} />
          Back to sign in
        </Link>
      </div>
    );
  }

  /* ── Form state ─────────────────────────────────────────────────────────── */

  return (
    <div className="flex flex-col gap-6">
      {/* Heading */}
      <div>
        <h2 className="text-lg font-semibold text-text-primary">Reset your password</h2>
        <p className="text-sm text-text-secondary mt-1">
          Enter your account email and we'll send you a reset link.
        </p>
      </div>

      {/* Form */}
      <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
        <Input
          label="Email address"
          id="forgot-email"
          type="email"
          autoComplete="email"
          placeholder="you@organisation.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          disabled={isLoading}
          startAdornment={<Mail size={15} />}
        />

        {/* Error message */}
        {error && (
          <p
            role="alert"
            className="text-sm text-accent-red bg-accent-red/8 border border-accent-red/25 rounded-md px-3 py-2"
          >
            {error}
          </p>
        )}

        <Button
          type="submit"
          variant="primary"
          size="lg"
          loading={isLoading}
          disabled={isLoading}
          className="w-full"
        >
          {isLoading ? 'Sending…' : 'Send reset link'}
        </Button>
      </form>

      {/* Back to login */}
      <Link
        to="/login"
        className="inline-flex items-center justify-center gap-1.5 text-sm text-text-muted hover:text-accent-green transition-colors"
      >
        <ArrowLeft size={14} />
        Back to sign in
      </Link>
    </div>
  );
}
