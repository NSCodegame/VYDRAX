/**
 * CameraStatusPanel — Camera status overview grid.
 *
 * Renders a compact grid of small camera cards, each showing a colour-coded
 * status dot, the camera name, type, and location.  Counts per status are
 * shown in the header summary row.
 */

import { Camera as CameraIcon } from 'lucide-react';
import { statusDotClass, getStatusTextClass } from '../../utils/severity';
import { SkeletonCard } from '../ui';
import { CameraStatus } from '../../types';
import type { Camera } from '../../types';

// ── Types ─────────────────────────────────────────────────────────────────────

interface Props {
  cameras: Camera[];
  loading: boolean;
}

// ── Sub-component: single camera card ─────────────────────────────────────────

function CameraCard({ camera }: { camera: Camera }) {
  const dotClass = statusDotClass(camera.status);
  const textClass = getStatusTextClass(camera.status);

  return (
    <div className="rounded-lg border border-border bg-bg-secondary p-3 flex flex-col gap-2 hover:border-border-hover transition-colors">
      {/* Status dot + name */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className={`inline-block h-2 w-2 rounded-full flex-shrink-0 ${dotClass}`} />
          <span className="text-sm font-medium text-text-primary truncate">
            {camera.name}
          </span>
        </div>
        <span className={`text-[10px] font-bold uppercase tracking-wide whitespace-nowrap ${textClass}`}>
          {camera.status}
        </span>
      </div>

      {/* Meta: type and location */}
      <div className="flex items-center gap-1.5 text-xs text-text-secondary">
        <CameraIcon className="h-3 w-3 flex-shrink-0" />
        <span className="truncate">
          {camera.camera_type}
          {camera.location_name && ` · ${camera.location_name}`}
        </span>
      </div>
    </div>
  );
}

// ── Status summary badge ───────────────────────────────────────────────────────

interface SummaryBadgeProps {
  status: CameraStatus;
  count: number;
}

const STATUS_LABEL: Record<CameraStatus, string> = {
  [CameraStatus.ONLINE]: 'Online',
  [CameraStatus.OFFLINE]: 'Offline',
  [CameraStatus.MAINTENANCE]: 'Maintenance',
  [CameraStatus.ERROR]: 'Error',
};

function SummaryBadge({ status, count }: SummaryBadgeProps) {
  const dotClass = statusDotClass(status);
  const textClass = getStatusTextClass(status);
  return (
    <span className="flex items-center gap-1.5">
      <span className={`inline-block h-2 w-2 rounded-full ${dotClass}`} />
      <span className={`text-xs font-semibold tabular-nums ${textClass}`}>
        {count}
      </span>
      <span className="text-xs text-text-secondary">{STATUS_LABEL[status]}</span>
    </span>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export function CameraStatusPanel({ cameras, loading }: Props) {
  if (loading) {
    return (
      <div className="flex flex-col gap-3">
        <div className="flex gap-4">
          {[1, 2, 3, 4].map((i) => (
            <SkeletonCard key={i} className="h-6 w-20" />
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <SkeletonCard key={i} className="h-20" />
          ))}
        </div>
      </div>
    );
  }

  // Count per status
  const counts = cameras.reduce<Record<string, number>>(
    (acc, cam) => {
      acc[cam.status] = (acc[cam.status] ?? 0) + 1;
      return acc;
    },
    {},
  );

  const statuses: CameraStatus[] = [
    CameraStatus.ONLINE,
    CameraStatus.OFFLINE,
    CameraStatus.MAINTENANCE,
    CameraStatus.ERROR,
  ];

  return (
    <div className="flex h-full flex-col gap-3">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
          Camera Status
        </h3>
        {cameras.length > 0 && (
          <div className="flex flex-wrap gap-4">
            {statuses.map((s) =>
              (counts[s] ?? 0) > 0 ? (
                <SummaryBadge key={s} status={s} count={counts[s]} />
              ) : null,
            )}
          </div>
        )}
      </div>

      {/* Grid */}
      {cameras.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-10 gap-2">
          <CameraIcon className="h-8 w-8 text-text-tertiary" />
          <p className="text-sm text-text-secondary">No cameras configured</p>
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4 overflow-y-auto pr-1 scrollbar-thin scrollbar-track-transparent scrollbar-thumb-border"
          style={{ maxHeight: 320 }}
        >
          {cameras.map((cam) => (
            <CameraCard key={cam.id} camera={cam} />
          ))}
        </div>
      )}
    </div>
  );
}
