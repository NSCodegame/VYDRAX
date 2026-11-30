/**
 * EventTimeline — Live scrolling event list.
 *
 * Subscribes to `incident_created`, `incident_updated`, and `camera_status`
 * WebSocket events.  New events animate in at the top.  Each entry shows an
 * icon, event type badge, description, and a relative timestamp.
 */

import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle,
  Camera,
  WifiOff,
  Wifi,
  RefreshCw,
  Bell,
} from 'lucide-react';
import { useWebSocket } from '../../contexts/WebSocketContext';
import { formatTimestamp } from '../../utils/formatters';
import { getSeverityColor, getStatusColor } from '../../utils/severity';

// ── Types ─────────────────────────────────────────────────────────────────────

type EventKind =
  | 'incident_created'
  | 'incident_updated'
  | 'camera_online'
  | 'camera_offline'
  | 'camera_status';

interface TimelineEvent {
  id: string;
  kind: EventKind;
  title: string;
  description: string;
  timestamp: string;
  accentColor: string;
  isNew?: boolean;
}

interface Props {
  initialEvents?: unknown[];
}

// ── Helpers ───────────────────────────────────────────────────────────────────

let _seq = 0;
function uid() {
  return `evt-${Date.now()}-${++_seq}`;
}

function iconForKind(kind: EventKind, color: string) {
  const cls = `h-4 w-4 flex-shrink-0`;
  switch (kind) {
    case 'incident_created':
      return <AlertTriangle className={cls} style={{ color }} />;
    case 'incident_updated':
      return <RefreshCw className={cls} style={{ color }} />;
    case 'camera_online':
      return <Wifi className={cls} style={{ color }} />;
    case 'camera_offline':
      return <WifiOff className={cls} style={{ color }} />;
    case 'camera_status':
      return <Camera className={cls} style={{ color }} />;
    default:
      return <Bell className={cls} style={{ color }} />;
  }
}

function kindLabel(kind: EventKind): string {
  switch (kind) {
    case 'incident_created': return 'NEW INCIDENT';
    case 'incident_updated': return 'UPDATED';
    case 'camera_online':    return 'CAMERA ONLINE';
    case 'camera_offline':   return 'CAMERA OFFLINE';
    case 'camera_status':    return 'CAMERA STATUS';
    default:                 return 'EVENT';
  }
}

/** Map an `incident_created` payload to a timeline event. */
function fromIncidentCreated(payload: unknown): TimelineEvent {
  const p = payload as {
    id?: string;
    title?: string;
    severity?: string;
    category?: string;
    camera_name?: string;
  };
  const severity = p.severity ?? 'LOW';
  return {
    id: uid(),
    kind: 'incident_created',
    title: p.title ?? 'Incident detected',
    description: [
      p.category?.replace(/_/g, ' '),
      p.camera_name && `on ${p.camera_name}`,
    ]
      .filter(Boolean)
      .join(' '),
    timestamp: new Date().toISOString(),
    accentColor: getSeverityColor(severity),
    isNew: true,
  };
}

/** Map an `incident_updated` payload to a timeline event. */
function fromIncidentUpdated(payload: unknown): TimelineEvent {
  const p = payload as {
    id?: string;
    title?: string;
    verification_status?: string;
    assigned_name?: string;
  };
  const status = p.verification_status ?? 'PENDING';
  return {
    id: uid(),
    kind: 'incident_updated',
    title: p.title ?? 'Incident updated',
    description: [
      status.replace(/_/g, ' '),
      p.assigned_name && `assigned to ${p.assigned_name}`,
    ]
      .filter(Boolean)
      .join(' · '),
    timestamp: new Date().toISOString(),
    accentColor: getStatusColor(status),
    isNew: true,
  };
}

/** Map a `camera_status` payload to a timeline event. */
function fromCameraStatus(payload: unknown): TimelineEvent {
  const p = payload as {
    id?: string;
    name?: string;
    status?: string;
    location_name?: string;
  };
  const status = (p.status ?? 'UNKNOWN').toUpperCase();
  const kind: EventKind =
    status === 'ONLINE' ? 'camera_online' : status === 'OFFLINE' ? 'camera_offline' : 'camera_status';

  return {
    id: uid(),
    kind,
    title: p.name ?? 'Camera status changed',
    description: [
      `Status: ${status}`,
      p.location_name && `at ${p.location_name}`,
    ]
      .filter(Boolean)
      .join(' · '),
    timestamp: new Date().toISOString(),
    accentColor: getStatusColor(status),
    isNew: true,
  };
}

const MAX_EVENTS = 50;

// ── Main component ────────────────────────────────────────────────────────────

export function EventTimeline({ initialEvents = [] }: Props) {
  const { subscribe } = useWebSocket();

  // Seed from initialEvents if provided (expected same shape as TimelineEvent).
  const [events, setEvents] = useState<TimelineEvent[]>(() =>
    (initialEvents as TimelineEvent[]).slice(0, MAX_EVENTS),
  );

  const listRef = useRef<HTMLDivElement>(null);

  // Strip the `isNew` flag after the CSS transition finishes.
  function addEvent(evt: TimelineEvent) {
    setEvents((prev) => [evt, ...prev].slice(0, MAX_EVENTS));
    setTimeout(() => {
      setEvents((prev) =>
        prev.map((e) => (e.id === evt.id ? { ...e, isNew: false } : e)),
      );
    }, 600);
  }

  useEffect(() => {
    const unsubCreated = subscribe('incident_created', (data) => {
      addEvent(fromIncidentCreated(data));
    });
    const unsubUpdated = subscribe('incident_updated', (data) => {
      addEvent(fromIncidentUpdated(data));
    });
    const unsubCamera = subscribe('camera_status', (data) => {
      addEvent(fromCameraStatus(data));
    });

    return () => {
      unsubCreated();
      unsubUpdated();
      unsubCamera();
    };
    // addEvent is defined in function scope — stable
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subscribe]);

  return (
    <div className="flex h-full flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
          Live Event Feed
        </h3>
        {events.length > 0 && (
          <span className="rounded-full bg-accent-green/10 px-2 py-0.5 text-xs font-semibold text-accent-green">
            {events.length}
          </span>
        )}
      </div>

      {/* Scrollable list */}
      <div
        ref={listRef}
        className="flex-1 overflow-y-auto space-y-1 pr-1 scrollbar-thin scrollbar-track-transparent scrollbar-thumb-border"
        style={{ maxHeight: 320 }}
      >
        {events.length === 0 && (
          <div className="flex flex-col items-center justify-center py-10 gap-2">
            <CheckCircle className="h-8 w-8 text-text-tertiary" />
            <p className="text-sm text-text-secondary">No events yet</p>
            <p className="text-xs text-text-tertiary">
              New events will appear here in real time
            </p>
          </div>
        )}

        {events.map((evt) => (
          <div
            key={evt.id}
            className={[
              'flex items-start gap-3 rounded-lg px-3 py-2.5 transition-all duration-500',
              evt.isNew
                ? 'bg-accent-green/8 border border-accent-green/20'
                : 'bg-bg-secondary border border-transparent hover:border-border',
            ].join(' ')}
          >
            {/* Icon */}
            <div className="mt-0.5">{iconForKind(evt.kind, evt.accentColor)}</div>

            {/* Content */}
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span
                  className="text-[10px] font-bold tracking-wider uppercase"
                  style={{ color: evt.accentColor }}
                >
                  {kindLabel(evt.kind)}
                </span>
                <span className="text-xs text-text-tertiary ml-auto whitespace-nowrap">
                  {formatTimestamp(evt.timestamp, 'relative')}
                </span>
              </div>
              <p className="mt-0.5 text-sm font-medium text-text-primary truncate">
                {evt.title}
              </p>
              {evt.description && (
                <p className="mt-0.5 text-xs text-text-secondary truncate">
                  {evt.description}
                </p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
