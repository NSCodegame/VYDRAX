/**
 * VYDRAX Topbar — Top navigation bar.
 *
 * Features:
 * - Demo mode banner (yellow badge) when demo data is detected via WS or env.
 * - Notification bell with live unread count badge, subscribed to WS events.
 * - User avatar/name dropdown: role display, profile link, logout button.
 * - WebSocket connection indicator.
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate, NavLink } from 'react-router-dom';
import {
  Bell,
  LogOut,
  User as UserIcon,
  Wifi,
  WifiOff,
  ChevronDown,
  Settings,
  AlertCircle,
} from 'lucide-react';
import { clsx } from 'clsx';
import { useAuth } from '../../contexts/AuthContext';
import { useWebSocket } from '../../contexts/WebSocketContext';
import { notificationsApi } from '../../services/notificationsApi';

// ── Demo detection ────────────────────────────────────────────────────────────

function useIsDemoMode(): boolean {
  // Check VITE_DEMO_MODE env var; fall back to false.
  return import.meta.env.VITE_DEMO_MODE === 'true';
}

// ── User initials helper ──────────────────────────────────────────────────────

function getInitials(name?: string | null, username?: string): string {
  const source = name || username || '?';
  const parts = source.trim().split(/\s+/);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

// ── Component ─────────────────────────────────────────────────────────────────

export function Topbar() {
  const { user, logout } = useAuth();
  const { isConnected, subscribe } = useWebSocket();
  const navigate = useNavigate();
  const isDemoMode = useIsDemoMode();

  const [unread, setUnread] = useState(0);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // ── Fetch initial unread count ──────────────────────────────────────────────

  useEffect(() => {
    notificationsApi
      .getUnreadCount()
      .then((r) => setUnread(r.count ?? 0))
      .catch(() => {});

    const interval = setInterval(() => {
      notificationsApi
        .getUnreadCount()
        .then((r) => setUnread(r.count ?? 0))
        .catch(() => {});
    }, 30_000);

    return () => clearInterval(interval);
  }, []);

  // ── Subscribe to real-time notification events ──────────────────────────────

  useEffect(() => {
    const unsub = subscribe('notification', () => {
      setUnread((prev) => prev + 1);
    });
    return unsub;
  }, [subscribe]);

  // ── Close dropdown on outside click ────────────────────────────────────────

  useEffect(() => {
    if (!dropdownOpen) return;

    function handleClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [dropdownOpen]);

  // ── Logout handler ──────────────────────────────────────────────────────────

  const handleLogout = useCallback(async () => {
    setDropdownOpen(false);
    await logout();
    navigate('/login', { replace: true });
  }, [logout, navigate]);

  const displayName = user?.full_name || user?.username || 'User';
  const roleName = user?.role?.name || 'User';
  const initials = getInitials(user?.full_name, user?.username);

  return (
    <header
      className="h-14 flex-shrink-0 bg-bg-secondary border-b border-border flex items-center px-4 gap-3"
      style={{ zIndex: 'var(--z-raised)' }}
    >
      {/* ── Left section: Demo banner + WS status ── */}
      <div className="flex items-center gap-3 flex-1 min-w-0">
        {isDemoMode && (
          <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-semibold bg-amber-500/15 text-amber-400 border border-amber-500/30 flex-shrink-0">
            <AlertCircle size={12} />
            DEMO MODE
          </span>
        )}

        <div className="flex items-center gap-1.5 text-xs flex-shrink-0">
          {isConnected ? (
            <>
              <Wifi size={13} className="text-accent-green" />
              <span className="text-accent-green hidden sm:inline">Live</span>
            </>
          ) : (
            <>
              <WifiOff size={13} className="text-accent-red" />
              <span className="text-accent-red hidden sm:inline">Offline</span>
            </>
          )}
        </div>
      </div>

      {/* ── Right section: Bell + user dropdown ── */}
      <div className="flex items-center gap-2 flex-shrink-0">

        {/* Notification bell */}
        <button
          onClick={() => {
            setUnread(0);
            navigate('/notifications');
          }}
          aria-label={`Notifications${unread > 0 ? ` (${unread} unread)` : ''}`}
          className="relative p-2 rounded-md text-text-secondary hover:bg-bg-tertiary hover:text-text-primary transition-colors duration-150"
        >
          <Bell size={18} />
          {unread > 0 && (
            <span
              className="absolute top-1 right-1 min-w-[16px] h-4 px-0.5 flex items-center justify-center rounded-full bg-accent-red text-white text-[10px] font-bold leading-none"
              aria-hidden
            >
              {unread > 99 ? '99+' : unread}
            </span>
          )}
        </button>

        {/* User dropdown */}
        <div ref={dropdownRef} className="relative">
          <button
            onClick={() => setDropdownOpen((v) => !v)}
            aria-expanded={dropdownOpen}
            aria-haspopup="true"
            className={clsx(
              'flex items-center gap-2 px-2 py-1.5 rounded-md transition-colors duration-150',
              'text-text-secondary hover:bg-bg-tertiary hover:text-text-primary',
              dropdownOpen && 'bg-bg-tertiary text-text-primary',
            )}
          >
            {/* Avatar circle */}
            <div className="w-7 h-7 rounded-full bg-accent-green/20 border border-accent-green/40 flex items-center justify-center flex-shrink-0">
              <span className="text-accent-green text-xs font-bold leading-none">
                {initials}
              </span>
            </div>

            {/* Name + role (hidden on very small screens) */}
            <div className="text-left hidden sm:block min-w-0">
              <div className="text-sm font-medium text-text-primary truncate max-w-[120px] leading-none">
                {displayName}
              </div>
              <div className="text-[10px] text-text-muted truncate max-w-[120px] leading-tight mt-0.5">
                {roleName}
              </div>
            </div>

            <ChevronDown
              size={14}
              className={clsx('transition-transform duration-150', dropdownOpen && 'rotate-180')}
            />
          </button>

          {/* Dropdown menu */}
          {dropdownOpen && (
            <div
              className={clsx(
                'absolute right-0 top-full mt-1 w-56 rounded-lg shadow-lg',
                'bg-bg-tertiary border border-border',
                'py-1 z-50',
              )}
              role="menu"
            >
              {/* User info header */}
              <div className="px-3 py-2.5 border-b border-border">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-full bg-accent-green/20 border border-accent-green/40 flex items-center justify-center flex-shrink-0">
                    <span className="text-accent-green text-sm font-bold leading-none">
                      {initials}
                    </span>
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm font-semibold text-text-primary truncate">
                      {displayName}
                    </div>
                    <div className="text-xs text-text-secondary truncate">
                      {user?.email}
                    </div>
                    <div className="text-[10px] text-accent-green font-medium mt-0.5 truncate">
                      {roleName}
                    </div>
                  </div>
                </div>
              </div>

              {/* Menu items */}
              <NavLink
                to="/settings"
                onClick={() => setDropdownOpen(false)}
                className="flex items-center gap-2.5 px-3 py-2 text-sm text-text-secondary hover:bg-bg-hover hover:text-text-primary transition-colors duration-150"
                role="menuitem"
              >
                <Settings size={15} />
                System Settings
              </NavLink>

              <NavLink
                to="/users"
                onClick={() => setDropdownOpen(false)}
                className="flex items-center gap-2.5 px-3 py-2 text-sm text-text-secondary hover:bg-bg-hover hover:text-text-primary transition-colors duration-150"
                role="menuitem"
              >
                <UserIcon size={15} />
                User Management
              </NavLink>

              <div className="border-t border-border mt-1 pt-1">
                <button
                  onClick={handleLogout}
                  className="flex items-center gap-2.5 w-full px-3 py-2 text-sm text-text-secondary hover:bg-accent-red/10 hover:text-accent-red transition-colors duration-150"
                  role="menuitem"
                >
                  <LogOut size={15} />
                  Sign Out
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
