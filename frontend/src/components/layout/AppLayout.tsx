/**
 * VYDRAX AppLayout — Protected layout wrapper.
 *
 * - Redirects unauthenticated visitors to /login.
 * - Renders Sidebar + Topbar + <Outlet /> for page content.
 * - On mobile (< md breakpoint) the sidebar is hidden by default and
 *   toggled via an overlay drawer. The Topbar emits a toggle event via
 *   a shared state prop threaded through context-free prop drilling
 *   (mobile overlay is self-contained here to keep things simple).
 */

import { useEffect, useState, useCallback } from 'react';
import { Outlet, Navigate } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { clsx } from 'clsx';
import { useAuth } from '../../contexts/AuthContext';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

// ── Loading screen ────────────────────────────────────────────────────────────

function AuthLoadingScreen() {
  return (
    <div className="flex h-screen items-center justify-center bg-bg-primary">
      <div className="flex flex-col items-center gap-3">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-accent-green border-t-transparent" />
        <p className="text-sm text-text-secondary">Authenticating…</p>
      </div>
    </div>
  );
}

// ── Component ─────────────────────────────────────────────────────────────────

export function AppLayout() {
  const { isAuthenticated, isLoading } = useAuth();

  // Mobile sidebar overlay state
  const [mobileOpen, setMobileOpen] = useState(false);

  // Close mobile sidebar on wide viewports
  useEffect(() => {
    function handleResize() {
      if (window.innerWidth >= 768) {
        setMobileOpen(false);
      }
    }
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const closeMobile = useCallback(() => setMobileOpen(false), []);

  if (isLoading) return <AuthLoadingScreen />;
  if (!isAuthenticated) return <Navigate to="/login" replace />;

  return (
    <div className="flex h-screen overflow-hidden" style={{ backgroundColor: 'var(--color-bg-primary)' }}>

      {/* ── Desktop sidebar (always visible on md+) ── */}
      <div className="hidden md:flex h-full">
        <Sidebar />
      </div>

      {/* ── Mobile sidebar overlay ── */}
      {mobileOpen && (
        <>
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 md:hidden"
            onClick={closeMobile}
            aria-hidden
          />
          {/* Drawer */}
          <div className="fixed inset-y-0 left-0 z-50 md:hidden flex">
            <Sidebar />
            <button
              onClick={closeMobile}
              aria-label="Close sidebar"
              className="absolute top-3 right-3 p-1 rounded text-text-secondary hover:text-text-primary"
            >
              <X size={18} />
            </button>
          </div>
        </>
      )}

      {/* ── Main content area ── */}
      <div className="flex flex-col flex-1 min-w-0 overflow-hidden">

        {/* Mobile hamburger button injected above the topbar */}
        <div className="md:hidden flex items-center px-4 h-14 bg-bg-secondary border-b border-border flex-shrink-0">
          <button
            onClick={() => setMobileOpen(true)}
            aria-label="Open sidebar"
            className={clsx(
              'p-1.5 rounded-md text-text-secondary hover:bg-bg-tertiary hover:text-text-primary',
              'transition-colors duration-150',
            )}
          >
            <Menu size={20} />
          </button>
          <span className="ml-3 text-sm font-bold text-text-primary tracking-tight">VYDRAX</span>
        </div>

        {/* Topbar — hidden on mobile (mobile has its own minimal header above) */}
        <div className="hidden md:block">
          <Topbar />
        </div>

        {/* Page content */}
        <main
          className="flex-1 overflow-auto scrollbar-vydrax"
          style={{ padding: '1.5rem' }}
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
