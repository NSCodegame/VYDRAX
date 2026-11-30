/**
 * VYDRAX LoginPage
 *
 * Rendered as <Outlet /> inside AuthLayout.
 * Calls useAuth().login() which stores the token and sets the user.
 * Redirects to /dashboard on success.
 */

import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Mail, Lock, ArrowRight, Zap } from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setIsLoading(true);
    try {
      await login(email, password);
      navigate('/dashboard', { replace: true });
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Invalid credentials. Please check your email and password.',
      );
    } finally {
      setIsLoading(false);
    }
  }

  function fillDemo() {
    setEmail('admin@vydrax.demo');
    setPassword('Admin@123');
    setError(null);
  }

  return (
    <div className="flex flex-col gap-5">

      {/* Heading */}
      <div className="mb-1">
        <h2
          className="text-xl font-bold"
          style={{ color: 'var(--color-text-primary)', letterSpacing: '-0.02em' }}
        >
          Welcome back
        </h2>
        <p className="text-sm mt-1" style={{ color: 'var(--color-text-secondary)' }}>
          Sign in to your VYDRAX account
        </p>
      </div>

      {/* Error banner */}
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg px-3.5 py-3 text-sm"
          style={{
            backgroundColor: 'rgba(255,59,59,0.08)',
            border: '1px solid rgba(255,59,59,0.25)',
            color: 'var(--color-accent-red)',
          }}
        >
          <span className="mt-0.5 shrink-0 text-base leading-none">?</span>
          <span>{error}</span>
        </div>
      )}

      {/* Form */}
      <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>

        {/* Email */}
        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="login-email"
            className="text-xs font-semibold uppercase tracking-wider"
            style={{ color: 'var(--color-text-muted)' }}
          >
            Email Address
          </label>
          <div className="relative">
            <Mail
              size={15}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
              style={{ color: 'var(--color-text-muted)' }}
            />
            <input
              id="login-email"
              type="email"
              autoComplete="email"
              placeholder="you@organisation.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              disabled={isLoading}
              className="w-full pl-9 pr-4 py-2.5 text-sm rounded-lg outline-none transition-all disabled:opacity-50"
              style={{
                backgroundColor: 'var(--color-bg-hover)',
                border: '1px solid var(--color-border)',
                color: 'var(--color-text-primary)',
              }}
              onFocus={(e) => { e.currentTarget.style.borderColor = 'rgba(0,255,157,0.5)'; e.currentTarget.style.boxShadow = '0 0 0 3px rgba(0,255,157,0.08)'; }}
              onBlur={(e)  => { e.currentTarget.style.borderColor = 'var(--color-border)'; e.currentTarget.style.boxShadow = 'none'; }}
            />
          </div>
        </div>

        {/* Password */}
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <label
              htmlFor="login-password"
              className="text-xs font-semibold uppercase tracking-wider"
              style={{ color: 'var(--color-text-muted)' }}
            >
              Password
            </label>
            <Link
              to="/forgot-password"
              className="text-xs transition-colors"
              style={{ color: 'var(--color-text-muted)' }}
              onMouseEnter={(e) => { (e.currentTarget as HTMLAnchorElement).style.color = 'var(--color-accent-green)'; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLAnchorElement).style.color = 'var(--color-text-muted)'; }}
            >
              Forgot password?
            </Link>
          </div>
          <div className="relative">
            <Lock
              size={15}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
              style={{ color: 'var(--color-text-muted)' }}
            />
            <input
              id="login-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              disabled={isLoading}
              className="w-full pl-9 pr-11 py-2.5 text-sm rounded-lg outline-none transition-all disabled:opacity-50"
              style={{
                backgroundColor: 'var(--color-bg-hover)',
                border: '1px solid var(--color-border)',
                color: 'var(--color-text-primary)',
              }}
              onFocus={(e) => { e.currentTarget.style.borderColor = 'rgba(0,255,157,0.5)'; e.currentTarget.style.boxShadow = '0 0 0 3px rgba(0,255,157,0.08)'; }}
              onBlur={(e)  => { e.currentTarget.style.borderColor = 'var(--color-border)'; e.currentTarget.style.boxShadow = 'none'; }}
            />
            <button
              type="button"
              className="absolute right-3 top-1/2 -translate-y-1/2 transition-colors"
              style={{ color: 'var(--color-text-muted)' }}
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              tabIndex={-1}
              onMouseEnter={(e) => { (e.currentTarget as HTMLButtonElement).style.color = 'var(--color-text-secondary)'; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLButtonElement).style.color = 'var(--color-text-muted)'; }}
            >
              {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          </div>
        </div>

        {/* Submit */}
        <button
          type="submit"
          disabled={isLoading}
          className="relative w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg text-sm font-semibold transition-all mt-1 overflow-hidden disabled:opacity-60 disabled:cursor-not-allowed group"
          style={{
            backgroundColor: isLoading ? 'rgba(0,255,157,0.6)' : 'var(--color-accent-green)',
            color: '#0a0d14',
            boxShadow: isLoading ? 'none' : '0 0 20px rgba(0,255,157,0.25)',
          }}
          onMouseEnter={(e) => { if (!isLoading) (e.currentTarget as HTMLButtonElement).style.boxShadow = '0 0 28px rgba(0,255,157,0.4)'; }}
          onMouseLeave={(e) => { (e.currentTarget as HTMLButtonElement).style.boxShadow = isLoading ? 'none' : '0 0 20px rgba(0,255,157,0.25)'; }}
        >
          {isLoading ? (
            <>
              <span className="inline-block w-4 h-4 rounded-full border-2 border-current border-t-transparent animate-spin" />
              Signing in…
            </>
          ) : (
            <>
              Sign in
              <ArrowRight size={15} className="transition-transform group-hover:translate-x-0.5" />
            </>
          )}
        </button>
      </form>

      {/* Demo credentials */}
      <button
        type="button"
        onClick={fillDemo}
        className="w-full rounded-xl px-4 py-3 text-left transition-all group"
        style={{
          backgroundColor: 'rgba(0,255,157,0.03)',
          border: '1px dashed rgba(0,255,157,0.2)',
        }}
        onMouseEnter={(e) => {
          const el = e.currentTarget as HTMLButtonElement;
          el.style.backgroundColor = 'rgba(0,255,157,0.06)';
          el.style.borderColor = 'rgba(0,255,157,0.35)';
        }}
        onMouseLeave={(e) => {
          const el = e.currentTarget as HTMLButtonElement;
          el.style.backgroundColor = 'rgba(0,255,157,0.03)';
          el.style.borderColor = 'rgba(0,255,157,0.2)';
        }}
        aria-label="Fill in demo credentials"
      >
        <div className="flex items-center gap-2 mb-1">
          <Zap size={12} style={{ color: 'var(--color-accent-green)' }} />
          <span className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--color-accent-green)' }}>
            Quick demo access
          </span>
        </div>
        <p className="text-xs font-mono" style={{ color: 'var(--color-text-muted)' }}>
          admin@vydrax.demo&nbsp;&nbsp;·&nbsp;&nbsp;Admin@123
        </p>
        <p className="text-xs mt-1" style={{ color: 'var(--color-text-muted)', opacity: 0.6 }}>
          Click to fill credentials automatically
        </p>
      </button>

    </div>
  );
}
