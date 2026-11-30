/**
 * VYDRAX Sidebar — Collapsible navigation with role-based visibility.
 *
 * - Collapsed: icon-only (w-16). Expanded: icon + label (w-64).
 * - Collapse state persisted in localStorage under 'vydrax_sidebar_collapsed'.
 * - 17 nav items; restricted items hidden based on the authenticated user's role.
 */

import { useState, useCallback } from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Video,
  Camera,
  Brain,
  ShieldAlert,
  AlertTriangle,
  ClipboardList,
  Phone,
  Bell,
  Bot,
  MapPin,
  BarChart3,
  FileText,
  Building2,
  Users,
  Settings,
  ScrollText,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { clsx } from 'clsx';
import { useAuth } from '../../contexts/AuthContext';
import { UserRole } from '../../types';

// ── Sidebar width constants ───────────────────────────────────────────────────

const SIDEBAR_EXPANDED_WIDTH = 'w-64';
const SIDEBAR_COLLAPSED_WIDTH = 'w-16';
const STORAGE_KEY = 'vydrax_sidebar_collapsed';

// ── Role hierarchy helpers ────────────────────────────────────────────────────

type RoleVisibility =
  | 'all'
  | 'security_admin_up'
  | 'org_manager_up'
  | 'super_admin_only';

const ROLE_ORDER: UserRole[] = [
  UserRole.READ_ONLY_ANALYST,
  UserRole.SURVEILLANCE_OPERATOR,
  UserRole.EMERGENCY_RESPONSE_OPERATOR,
  UserRole.ORGANISATION_MANAGER,
  UserRole.SECURITY_ADMINISTRATOR,
  UserRole.SUPER_ADMINISTRATOR,
];

function roleIndex(role: string): number {
  return ROLE_ORDER.indexOf(role as UserRole);
}

function canSee(visibility: RoleVisibility, userRole: string | undefined): boolean {
  if (!userRole) return false;
  const idx = roleIndex(userRole);
  if (idx === -1) return false; // unknown role — deny

  switch (visibility) {
    case 'all':
      return true;
    case 'security_admin_up':
      return idx >= roleIndex(UserRole.SECURITY_ADMINISTRATOR);
    case 'org_manager_up':
      return idx >= roleIndex(UserRole.ORGANISATION_MANAGER);
    case 'super_admin_only':
      return userRole === UserRole.SUPER_ADMINISTRATOR;
    default:
      return false;
  }
}

// ── Nav item definitions ──────────────────────────────────────────────────────

interface NavItem {
  to: string;
  label: string;
  icon: React.ElementType;
  visibility: RoleVisibility;
}

const NAV_ITEMS: NavItem[] = [
  { to: '/dashboard',    label: 'Command Centre',      icon: LayoutDashboard, visibility: 'all' },
  { to: '/surveillance', label: 'Live Surveillance',   icon: Video,           visibility: 'all' },
  { to: '/cameras',      label: 'Camera Management',   icon: Camera,          visibility: 'all' },
  { to: '/detection',    label: 'AI Detection Centre', icon: Brain,           visibility: 'all' },
  { to: '/threats',      label: 'Threat Intelligence', icon: ShieldAlert,     visibility: 'all' },
  { to: '/incidents',    label: 'Active Incidents',    icon: AlertTriangle,   visibility: 'all' },
  { to: '/history',      label: 'Incident History',    icon: ClipboardList,   visibility: 'all' },
  { to: '/emergency',    label: 'Emergency Response',  icon: Phone,           visibility: 'all' },
  { to: '/notifications',label: 'Notification Centre', icon: Bell,            visibility: 'all' },
  { to: '/chatbot',      label: 'VYDRAX Intelligence', icon: Bot,             visibility: 'all' },
  { to: '/map',          label: 'Monitoring Map',      icon: MapPin,          visibility: 'all' },
  { to: '/analytics',    label: 'Analytics',           icon: BarChart3,       visibility: 'all' },
  { to: '/after-action', label: 'After-Action Reports',icon: FileText,        visibility: 'security_admin_up' },
  { to: '/organisation', label: 'Organisation',        icon: Building2,       visibility: 'org_manager_up' },
  { to: '/users',        label: 'User Management',     icon: Users,           visibility: 'super_admin_only' },
  { to: '/settings',     label: 'System Settings',     icon: Settings,        visibility: 'super_admin_only' },
  { to: '/audit',        label: 'Audit Logs',          icon: ScrollText,      visibility: 'super_admin_only' },
];

// ── Component ─────────────────────────────────────────────────────────────────

export function Sidebar() {
  const { user } = useAuth();
  const userRole = user?.role?.name;

  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });

  const toggleCollapsed = useCallback(() => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(STORAGE_KEY, String(next));
      } catch {
        // ignore
      }
      return next;
    });
  }, []);

  const visibleItems = NAV_ITEMS.filter((item) => canSee(item.visibility, userRole));

  return (
    <aside
      className={clsx(
        'relative h-screen flex flex-col flex-shrink-0 bg-bg-secondary border-r border-border',
        'transition-[width] duration-300 ease-in-out',
        collapsed ? SIDEBAR_COLLAPSED_WIDTH : SIDEBAR_EXPANDED_WIDTH,
      )}
    >
      {/* ── Brand header ── */}
      <div
        className={clsx(
          'flex items-center border-b border-border flex-shrink-0 overflow-hidden',
          collapsed ? 'justify-center p-3 h-14' : 'gap-2 px-4 h-14',
        )}
      >
        <div className="w-8 h-8 rounded bg-accent-green/20 flex items-center justify-center flex-shrink-0">
          <ShieldAlert size={16} className="text-accent-green" />
        </div>
        {!collapsed && (
          <div className="min-w-0 overflow-hidden">
            <h1 className="text-base font-bold text-text-primary tracking-tight leading-none">
              VYDRAX
            </h1>
            <p className="text-xs text-text-secondary truncate">Intelligence Platform</p>
          </div>
        )}
      </div>

      {/* ── Nav items ── */}
      <nav
        className="flex-1 overflow-y-auto overflow-x-hidden py-2 scrollbar-vydrax"
        aria-label="Main navigation"
      >
        {visibleItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              title={collapsed ? item.label : undefined}
              className={({ isActive }) =>
                clsx(
                  'flex items-center gap-3 py-2.5 text-sm transition-colors duration-150 overflow-hidden border-l-2',
                  collapsed ? 'justify-center px-0' : 'px-4',
                  isActive
                    ? 'bg-accent-green/10 text-accent-green border-accent-green'
                    : 'text-text-secondary hover:bg-bg-tertiary hover:text-text-primary border-transparent',
                )
              }
            >
              <Icon size={18} className="flex-shrink-0" />
              {!collapsed && (
                <span className="truncate leading-none">{item.label}</span>
              )}
            </NavLink>
          );
        })}
      </nav>

      {/* ── Collapse toggle ── */}
      <div className="flex-shrink-0 border-t border-border p-2">
        <button
          onClick={toggleCollapsed}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className={clsx(
            'flex items-center justify-center w-full rounded-md py-2 text-text-secondary',
            'hover:bg-bg-tertiary hover:text-text-primary transition-colors duration-150',
          )}
        >
          {collapsed ? (
            <ChevronRight size={16} />
          ) : (
            <>
              <ChevronLeft size={16} />
              <span className="ml-2 text-xs">Collapse</span>
            </>
          )}
        </button>
      </div>
    </aside>
  );
}
