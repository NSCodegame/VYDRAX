/**
 * NotificationCentrePage
 *
 * Paginated notification list with:
 *  - Channel icons (Bell / Mail / MessageSquare)
 *  - Severity badges and delivery-status indicators
 *  - Acknowledge button per notification
 *  - "Mark all as read" bulk action
 *  - Real-time updates via WebSocket (invalidates query + shows toast banner)
 *  - Unread count badge in the page header
 *  - Filter tabs: All | Unread | Dashboard | Email | SMS
 *  - Pagination (20 per page)
 */

import { useState, useEffect, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Bell,
  Mail,
  MessageSquare,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  AlertTriangle,
  Wifi,
} from 'lucide-react';
import { clsx } from 'clsx';

import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { SeverityBadge } from '../components/ui/Badge';
import { toast } from '../components/ui/Toast';

import { notificationsApi } from '../services/notificationsApi';
import { useWebSocket } from '../contexts/WebSocketContext';
import { formatTimestamp } from '../utils/formatters';

import type {
  Notification,
  NotificationChannel,
  NotificationStatus,
} from '../types';

// ── Constants ─────────────────────────────────────────────────────────────────

const PAGE_SIZE = 20;

// ── Types ─────────────────────────────────────────────────────────────────────

type TabKey = 'all' | 'unread' | 'DASHBOARD' | 'EMAIL' | 'SMS';

interface TabDef {
  key: TabKey;
  label: string;
}

const TABS: TabDef[] = [
  { key: 'all', label: 'All' },
  { key: 'unread', label: 'Unread' },
  { key: 'DASHBOARD', label: 'Dashboard' },
  { key: 'EMAIL', label: 'Email' },
  { key: 'SMS', label: 'SMS' },
];

// ── Helpers ───────────────────────────────────────────────────────────────────

function buildQueryParams(
  tab: TabKey,
  page: number,
): Record<string, unknown> {
  const params: Record<string, unknown> = { page, page_size: PAGE_SIZE };

  if (tab === 'unread') {
    params.acknowledged = false;
  } else if (tab === 'DASHBOARD' || tab === 'EMAIL' || tab === 'SMS') {
    params.channel = tab;
  }

  return params;
}

// ── Channel icon ──────────────────────────────────────────────────────────────

function ChannelIcon({ channel }: { channel: NotificationChannel | string }) {
  const cls = 'shrink-0';

  switch (channel) {
    case 'EMAIL':
      return <Mail size={16} className={clsx(cls, 'text-accent-cyan')} />;
    case 'SMS':
      return <MessageSquare size={16} className={clsx(cls, 'text-accent-amber')} />;
    case 'DASHBOARD':
    default:
      return <Bell size={16} className={clsx(cls, 'text-accent-green')} />;
  }
}

// ── Status dot + label ────────────────────────────────────────────────────────

const statusConfig: Record<
  string,
  { dotClass: string; label: string }
> = {
  QUEUED:       { dotClass: 'bg-text-muted',      label: 'Queued' },
  SENT:         { dotClass: 'bg-accent-cyan',     label: 'Sent' },
  DELIVERED:    { dotClass: 'bg-accent-green',    label: 'Delivered' },
  FAILED:       { dotClass: 'bg-accent-red',      label: 'Failed' },
  ACKNOWLEDGED: { dotClass: 'bg-text-muted',      label: 'Acknowledged' },
};

function StatusIndicator({ status }: { status: NotificationStatus | string }) {
  const cfg = statusConfig[status] ?? { dotClass: 'bg-text-muted', label: status };

  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={clsx('w-1.5 h-1.5 rounded-full shrink-0', cfg.dotClass)} />
      <span
        className={clsx(
          'text-xs',
          status === 'ACKNOWLEDGED' ? 'text-text-muted' : 'text-text-secondary',
        )}
      >
        {cfg.label}
      </span>
    </span>
  );
}

// ── Individual notification row ───────────────────────────────────────────────

interface NotificationRowProps {
  notification: Notification;
  onAcknowledge: (id: string) => void;
  isAcknowledging: boolean;
}

function NotificationRow({ notification, onAcknowledge, isAcknowledging }: NotificationRowProps) {
  const isUnread = notification.status !== 'ACKNOWLEDGED';
  const isAcknowledged = notification.status === 'ACKNOWLEDGED';

  return (
    <div
      className={clsx(
        'flex items-start gap-3 px-4 py-3.5 border-b border-border last:border-b-0 transition-colors duration-150',
        isUnread
          ? 'border-l-2 border-l-accent-green/70 bg-accent-green/[0.03] hover:bg-accent-green/[0.06]'
          : 'border-l-2 border-l-transparent hover:bg-bg-hover/50',
      )}
    >
      {/* Channel icon */}
      <div className="mt-0.5">
        <ChannelIcon channel={notification.channel} />
      </div>

      {/* Main content */}
      <div className="flex-1 min-w-0 space-y-1">
        {/* Title row */}
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={clsx(
              'text-sm font-medium leading-snug',
              isUnread ? 'text-text-primary' : 'text-text-secondary',
            )}
          >
            {notification.title}
          </span>
          <SeverityBadge severity={notification.severity} />
        </div>

        {/* Message (clamped to 2 lines) */}
        <p className="text-xs text-text-muted line-clamp-2 leading-relaxed">
          {notification.message}
        </p>

        {/* Meta row */}
        <div className="flex flex-wrap items-center gap-3 pt-0.5">
          <StatusIndicator status={notification.status} />
          <span className="text-xs text-text-muted">
            {formatTimestamp(notification.created_at, 'relative')}
          </span>
        </div>
      </div>

      {/* Acknowledge button */}
      {!isAcknowledged && (
        <div className="shrink-0 mt-0.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onAcknowledge(notification.id)}
            loading={isAcknowledging}
            disabled={isAcknowledging}
            aria-label={`Acknowledge: ${notification.title}`}
            className="text-xs whitespace-nowrap"
          >
            <CheckCheck size={12} />
            Ack
          </Button>
        </div>
      )}
    </div>
  );
}

// ── New-notification banner ────────────────────────────────────────────────────

function NewNotificationsBanner({ onDismiss }: { onDismiss: () => void }) {
  return (
    <div className="flex items-center justify-between gap-3 px-4 py-2.5 rounded-lg bg-accent-cyan/10 border border-accent-cyan/30 text-accent-cyan text-sm">
      <div className="flex items-center gap-2">
        <Wifi size={15} className="animate-pulse shrink-0" />
        <span className="font-medium">New notifications available</span>
      </div>
      <button
        onClick={onDismiss}
        className="text-xs text-accent-cyan/70 hover:text-accent-cyan underline underline-offset-2 transition-colors"
      >
        Dismiss
      </button>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export function NotificationCentrePage() {
  const queryClient = useQueryClient();
  const { subscribe } = useWebSocket();

  const [activeTab, setActiveTab] = useState<TabKey>('all');
  const [page, setPage] = useState(1);
  const [showBanner, setShowBanner] = useState(false);
  const [acknowledgingId, setAcknowledgingId] = useState<string | null>(null);

  const queryParams = buildQueryParams(activeTab, page);

  // ── Notifications list query ──────────────────────────────────────────────

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['notifications', 'list', queryParams],
    queryFn: () => notificationsApi.list(queryParams),
    staleTime: 15_000,
  });

  const notifications = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // ── Unread count query ────────────────────────────────────────────────────

  const { data: unreadData } = useQuery({
    queryKey: ['notifications', 'unread-count'],
    queryFn: () => notificationsApi.getUnreadCount(),
    staleTime: 15_000,
  });

  const unreadCount = unreadData?.count ?? 0;

  // ── WebSocket: invalidate on new notification ─────────────────────────────

  useEffect(() => {
    const unsub = subscribe('notification', () => {
      setShowBanner(true);
      queryClient.invalidateQueries({ queryKey: ['notifications', 'unread-count'] });
    });
    return unsub;
  }, [subscribe, queryClient]);

  // ── Acknowledge single ────────────────────────────────────────────────────

  const acknowledgeMutation = useMutation({
    mutationFn: (id: string) => notificationsApi.acknowledge(id),
    onMutate: (id) => setAcknowledgingId(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications', 'list'] });
      queryClient.invalidateQueries({ queryKey: ['notifications', 'unread-count'] });
      toast.success('Notification acknowledged');
    },
    onError: () => {
      toast.error('Failed to acknowledge notification');
    },
    onSettled: () => setAcknowledgingId(null),
  });

  // ── Acknowledge all ───────────────────────────────────────────────────────

  const acknowledgeAllMutation = useMutation({
    mutationFn: async () => {
      // Fetch all unacknowledged notifications (up to 200) and acknowledge each
      const result = await notificationsApi.list({ page: 1, page_size: 200, acknowledged: false });
      const pending = result.items.filter((n) => n.status !== 'ACKNOWLEDGED');
      await Promise.all(pending.map((n) => notificationsApi.acknowledge(n.id)));
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications', 'list'] });
      queryClient.invalidateQueries({ queryKey: ['notifications', 'unread-count'] });
      toast.success('All notifications acknowledged');
    },
    onError: () => {
      toast.error('Failed to acknowledge all notifications');
    },
  });

  // ── Tab/page change handlers ──────────────────────────────────────────────

  const handleTabChange = useCallback((tab: TabKey) => {
    setActiveTab(tab);
    setPage(1);
  }, []);

  const handleBannerDismiss = useCallback(() => {
    setShowBanner(false);
    queryClient.invalidateQueries({ queryKey: ['notifications', 'list'] });
  }, [queryClient]);

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6">

      {/* ── Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-bold text-text-primary">Notification Centre</h1>
            {unreadCount > 0 && (
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-accent-red/10 text-accent-red border border-accent-red/30">
                {unreadCount} unread
              </span>
            )}
          </div>
          <p className="text-text-secondary text-sm">
            Real-time security alerts and system notifications
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => refetch()}
            disabled={isFetching}
            aria-label="Refresh notifications"
          >
            <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
            Refresh
          </Button>
          {unreadCount > 0 && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => acknowledgeAllMutation.mutate()}
              loading={acknowledgeAllMutation.isPending}
              disabled={acknowledgeAllMutation.isPending}
            >
              <CheckCheck size={14} />
              Mark all as read
            </Button>
          )}
        </div>
      </div>

      {/* ── New notifications banner ── */}
      {showBanner && (
        <NewNotificationsBanner onDismiss={handleBannerDismiss} />
      )}

      {/* ── Filter tabs ── */}
      <div className="flex items-center gap-1 border-b border-border">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => handleTabChange(tab.key)}
            className={clsx(
              'px-4 py-2.5 text-sm font-medium transition-colors duration-150 border-b-2 -mb-px',
              activeTab === tab.key
                ? 'border-accent-green text-accent-green'
                : 'border-transparent text-text-secondary hover:text-text-primary hover:border-border',
            )}
          >
            {tab.label}
            {tab.key === 'unread' && unreadCount > 0 && (
              <span className="ml-1.5 inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full bg-accent-red/15 text-accent-red text-[10px] font-bold">
                {unreadCount > 99 ? '99+' : unreadCount}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* ── Loading skeleton ── */}
      {isLoading && (
        <div className="rounded-lg border border-border bg-bg-secondary overflow-hidden">
          {Array.from({ length: 8 }).map((_, i) => (
            <div
              key={i}
              className="flex items-start gap-3 px-4 py-3.5 border-b border-border last:border-b-0"
            >
              <div className="w-4 h-4 rounded bg-bg-hover animate-pulse mt-0.5 shrink-0" />
              <div className="flex-1 space-y-2">
                <div className="h-3.5 w-48 bg-bg-hover rounded animate-pulse" />
                <div className="h-3 w-72 bg-bg-hover rounded animate-pulse" />
                <div className="h-3 w-24 bg-bg-hover rounded animate-pulse" />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ── Error state ── */}
      {isError && !isLoading && (
        <div className="rounded-lg border border-accent-red/30 bg-accent-red/10 p-6 flex flex-col items-center gap-3 text-accent-red">
          <AlertTriangle size={24} className="shrink-0" />
          <p className="text-sm font-medium">Failed to load notifications.</p>
          <Button variant="danger" size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      )}

      {/* ── Notification list ── */}
      {!isLoading && !isError && (
        <>
          {notifications.length === 0 ? (
            <div className="rounded-lg border border-border bg-bg-secondary p-10 flex flex-col items-center gap-3 text-text-muted">
              <Bell size={28} className="opacity-40" />
              <p className="text-sm">No notifications found</p>
            </div>
          ) : (
            <div className="rounded-lg border border-border bg-bg-secondary overflow-hidden">
              {notifications.map((notification) => (
                <NotificationRow
                  key={notification.id}
                  notification={notification}
                  onAcknowledge={(id) => acknowledgeMutation.mutate(id)}
                  isAcknowledging={acknowledgingId === notification.id && acknowledgeMutation.isPending}
                />
              ))}
            </div>
          )}

          {/* ── Pagination ── */}
          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between gap-3 pt-1">
              <span className="text-xs text-text-muted">
                Showing {(page - 1) * PAGE_SIZE + 1}–
                {Math.min(page * PAGE_SIZE, total)} of {total} notifications
              </span>
              <div className="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                  aria-label="Previous page"
                >
                  <ChevronLeft size={14} />
                  Prev
                </Button>
                <Badge className="bg-bg-tertiary text-text-secondary border-border px-3 py-1">
                  {page} / {totalPages}
                </Badge>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  aria-label="Next page"
                >
                  Next
                  <ChevronRight size={14} />
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
