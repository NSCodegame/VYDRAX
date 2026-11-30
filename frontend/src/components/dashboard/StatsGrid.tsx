/**
 * StatsGrid — 6 stat cards with live WebSocket updates.
 *
 * Subscribes to `camera_status` and `incident_created` WebSocket events and
 * merges the incremental payloads into the initial overview data so counts
 * update in real time without a full refetch.
 */

import { useEffect, useState } from 'react';
import {
  Camera,
  WifiOff,
  AlertTriangle,
  Clock,
  CheckCircle,
  Wifi,
} from 'lucide-react';
import { useWebSocket } from '../../contexts/WebSocketContext';
import { SkeletonCard } from '../ui';
import type { DashboardOverview } from '../../types';

// ── Types ─────────────────────────────────────────────────────────────────────

interface Props {
  data: DashboardOverview;
  loading: boolean;
}

interface StatCardProps {
  label: string;
  value: number | string;
  subLabel?: string;
  icon: React.ReactNode;
  accentClass: string;
  borderClass: string;
  pulse?: boolean;
}

// ── Sub-component: single stat card ──────────────────────────────────────────

function StatCard({
  label,
  value,
  subLabel,
  icon,
  accentClass,
  borderClass,
  pulse = false,
}: StatCardProps) {
  return (
    <div
      className={`relative overflow-hidden rounded-xl border ${borderClass} bg-bg-secondary p-5 flex flex-col gap-3`}
    >
      {/* Top row: icon + pulse dot */}
      <div className="flex items-start justify-between">
        <div className={`rounded-lg p-2 ${accentClass} bg-opacity-10`}>
          {icon}
        </div>
        {pulse && (
          <span className="relative flex h-2.5 w-2.5 mt-1">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-accent-green opacity-75" />
            <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-accent-green" />
          </span>
        )}
      </div>

      {/* Value */}
      <div>
        <p className="text-3xl font-bold text-text-primary tabular-nums leading-none">
          {value}
        </p>
        {subLabel && (
          <p className="mt-1 text-xs text-text-secondary">{subLabel}</p>
        )}
      </div>

      {/* Label */}
      <p className="text-sm font-medium text-text-secondary">{label}</p>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export function StatsGrid({ data, loading }: Props) {
  const { subscribe } = useWebSocket();

  // Local counts start from the prop data; WebSocket events update them live.
  const [counts, setCounts] = useState<DashboardOverview>(data);

  // Sync whenever the parent refreshes the data (e.g. on poll interval).
  useEffect(() => {
    setCounts(data);
  }, [data]);

  // WebSocket subscriptions
  useEffect(() => {
    const unsubCamera = subscribe('camera_status', (payload) => {
      const p = payload as { status?: string };
      if (!p?.status) return;

      setCounts((prev) => {
        const wasOnline = false; // we don't track per-camera state here
        const nowOnline = p.status === 'ONLINE';
        const nowOffline = p.status === 'OFFLINE';

        return {
          ...prev,
          connected_cameras: nowOnline
            ? prev.connected_cameras + 1
            : wasOnline
            ? Math.max(0, prev.connected_cameras - 1)
            : prev.connected_cameras,
          offline_cameras: nowOffline
            ? prev.offline_cameras + 1
            : prev.offline_cameras,
        };
      });
    });

    const unsubIncident = subscribe('incident_created', (payload) => {
      const p = payload as { severity?: string };
      setCounts((prev) => ({
        ...prev,
        active_incidents: prev.active_incidents + 1,
        critical_incidents:
          p?.severity === 'CRITICAL'
            ? prev.critical_incidents + 1
            : prev.critical_incidents,
        pending_verification: prev.pending_verification + 1,
      }));
    });

    return () => {
      unsubCamera();
      unsubIncident();
    };
  }, [subscribe]);

  if (loading) {
    return (
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <SkeletonCard key={i} className="h-36" />
        ))}
      </div>
    );
  }

  const cards: StatCardProps[] = [
    {
      label: 'Total Cameras',
      value: counts.total_cameras,
      subLabel: `${counts.connected_cameras} online`,
      icon: <Camera className="h-5 w-5 text-accent-cyan" />,
      accentClass: 'bg-accent-cyan/10',
      borderClass: 'border-accent-cyan/20',
    },
    {
      label: 'Online Cameras',
      value: counts.connected_cameras,
      subLabel: 'Connected & streaming',
      icon: <Wifi className="h-5 w-5 text-accent-green" />,
      accentClass: 'bg-accent-green/10',
      borderClass: 'border-accent-green/20',
      pulse: counts.connected_cameras > 0,
    },
    {
      label: 'Offline Cameras',
      value: counts.offline_cameras,
      subLabel: 'Requires attention',
      icon: <WifiOff className="h-5 w-5 text-accent-red" />,
      accentClass: 'bg-accent-red/10',
      borderClass:
        counts.offline_cameras > 0
          ? 'border-accent-red/40'
          : 'border-border',
    },
    {
      label: 'Active Incidents',
      value: counts.active_incidents,
      subLabel: `${counts.critical_incidents} critical`,
      icon: <AlertTriangle className="h-5 w-5 text-accent-amber" />,
      accentClass: 'bg-accent-amber/10',
      borderClass:
        counts.critical_incidents > 0
          ? 'border-accent-red/40'
          : 'border-accent-amber/20',
      pulse: counts.critical_incidents > 0,
    },
    {
      label: 'Pending Verification',
      value: counts.pending_verification,
      subLabel: 'Awaiting review',
      icon: <Clock className="h-5 w-5 text-[#6b7cff]" />,
      accentClass: 'bg-[rgba(107,124,255,0.10)]',
      borderClass: 'border-[rgba(107,124,255,0.20)]',
    },
    {
      label: 'Resolved Today',
      value: counts.resolved_incidents,
      subLabel: 'Closed incidents',
      icon: <CheckCircle className="h-5 w-5 text-accent-green" />,
      accentClass: 'bg-accent-green/10',
      borderClass: 'border-accent-green/20',
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
      {cards.map((card) => (
        <StatCard key={card.label} {...card} />
      ))}
    </div>
  );
}
