/**
 * MonitoringMapPage — interactive Leaflet map showing:
 *   • Camera markers (colour-coded by status)
 *   • Active incident markers (colour-coded by severity, diamond/star shape)
 *   • Restricted zone polygons (semi-transparent amber overlay)
 *   • Click-to-sidebar detail panel for cameras and incidents
 *   • Demo notice banner
 *
 * Data sources: camerasApi + locationsApi (for camera coordinates via location),
 *               incidentsApi (active/unresolved incidents)
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Polygon,
  Tooltip,
  useMap,
} from 'react-leaflet';
import L from 'leaflet';
import { X, MapPin, AlertTriangle, Camera, Clock, Layers, Info } from 'lucide-react';
import { clsx } from 'clsx';

import { camerasApi, locationsApi } from '../services/camerasApi';
import { incidentsApi } from '../services/incidentsApi';
import { SeverityBadge, StatusBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { formatTimestamp } from '../utils/formatters';
import { getSeverityColor, getStatusColor } from '../utils/severity';

import type { Camera as CameraType, Incident, Location } from '../types';

// ── Fix Leaflet's broken default marker icons in Webpack/Vite bundles ─────────
// eslint-disable-next-line @typescript-eslint/no-explicit-any
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

// ── Types ─────────────────────────────────────────────────────────────────────

type SelectedItem =
  | { kind: 'camera'; camera: CameraType; location: Location | null }
  | { kind: 'incident'; incident: Incident; camera: CameraType | null };

// ── Colour helpers ─────────────────────────────────────────────────────────────

function cameraStatusColor(status: string): string {
  switch (status?.toUpperCase()) {
    case 'ONLINE':      return '#00ff9d';
    case 'OFFLINE':     return '#ff3b3b';
    case 'MAINTENANCE': return '#ffb300';
    case 'ERROR':       return '#ff3b3b';
    default:            return '#7a8499';
  }
}

function incidentSeverityColor(severity: string): string {
  return getSeverityColor(severity);
}

// ── Star / Diamond path as SVG DivIcon ────────────────────────────────────────

function makeIncidentIcon(severity: string): L.DivIcon {
  const color = incidentSeverityColor(severity);
  // 16×16 rotated square (diamond) SVG
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 20 20">
      <rect
        x="4" y="4" width="12" height="12"
        rx="1"
        transform="rotate(45 10 10)"
        fill="${color}"
        fill-opacity="0.9"
        stroke="${color}"
        stroke-width="1"
      />
    </svg>
  `;
  return L.divIcon({
    html: svg,
    className: '',
    iconSize: [20, 20],
    iconAnchor: [10, 10],
  });
}

// ── Recenter-on-load helper ──────────────────────────────────────────────────

function MapInitializer({ center }: { center: [number, number] }) {
  const map = useMap();
  const initialized = useRef(false);
  useEffect(() => {
    if (!initialized.current) {
      map.setView(center, 14);
      initialized.current = true;
    }
  }, [map, center]);
  return null;
}

// ── Main component ─────────────────────────────────────────────────────────────

export function MonitoringMapPage() {
  // Leaflet CSS — imported dynamically to avoid SSR/bundler issues
  useEffect(() => {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
    link.integrity = 'sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=';
    link.crossOrigin = '';
    if (!document.head.querySelector('link[href*="leaflet.css"]')) {
      document.head.appendChild(link);
    }
    return () => {
      // leave the stylesheet in place for SPA navigation
    };
  }, []);

  const [selectedItem, setSelectedItem] = useState<SelectedItem | null>(null);

  // ── Data fetching ────────────────────────────────────────────────────────────

  const { data: cameraList } = useQuery({
    queryKey: ['cameras', 'map'],
    queryFn: () => camerasApi.list({ page_size: 200 }),
    staleTime: 60_000,
  });

  const { data: locationList } = useQuery({
    queryKey: ['locations', 'map'],
    queryFn: () => locationsApi.list({ page_size: 100 }),
    staleTime: 60_000,
  });

  const { data: incidentList } = useQuery({
    queryKey: ['incidents', 'map'],
    queryFn: () =>
      incidentsApi.list({
        page_size: 100,
        verification_status: 'PENDING,CONFIRMED,UNDER_REVIEW,ESCALATED',
      }),
    staleTime: 30_000,
  });

  const cameras: CameraType[] = cameraList?.cameras ?? [];
  const locations: Location[] = Array.isArray((locationList as { locations?: Location[] })?.locations)
    ? ((locationList as { locations?: Location[] }).locations ?? [])
    : Array.isArray(locationList)
    ? (locationList as Location[])
    : [];
  const incidents: Incident[] = incidentList?.items ?? [];

  // ── Location lookup maps ─────────────────────────────────────────────────────

  const locationById = new Map<string, Location>(
    locations.map((loc) => [loc.id, loc]),
  );

  const cameraById = new Map<string, CameraType>(
    cameras.map((cam) => [cam.id, cam]),
  );

  // Build camera-id → {lat, lng} from camera's location
  const cameraCoords = new Map<string, [number, number]>();
  for (const cam of cameras) {
    if (!cam.location_id) continue;
    const loc = locationById.get(cam.location_id);
    if (loc?.latitude != null && loc.longitude != null) {
      // Add a small jitter so cameras at the same location don't stack exactly
      const jitter = () => (Math.random() - 0.5) * 0.0008;
      cameraCoords.set(cam.id, [loc.latitude + jitter(), loc.longitude + jitter()]);
    }
  }

  // ── Map centre — first location with coords, else Mumbai ────────────────────
  const mapCenter: [number, number] = (() => {
    for (const loc of locations) {
      if (loc.latitude != null && loc.longitude != null) {
        return [loc.latitude, loc.longitude];
      }
    }
    return [19.076, 72.878]; // Mumbai fallback
  })();

  // ── Detail panel helpers ─────────────────────────────────────────────────────

  const openCamera = useCallback(
    (cam: CameraType) => {
      const loc = cam.location_id ? locationById.get(cam.location_id) ?? null : null;
      setSelectedItem({ kind: 'camera', camera: cam, location: loc });
    },
    [locationById],
  );

  const openIncident = useCallback(
    (inc: Incident) => {
      const cam = inc.camera_id ? cameraById.get(inc.camera_id) ?? null : null;
      setSelectedItem({ kind: 'incident', incident: inc, camera: cam });
    },
    [cameraById],
  );

  const closePanel = useCallback(() => setSelectedItem(null), []);

  // ── Incidents with coords (via their camera) ─────────────────────────────────

  const incidentsWithCoords = incidents.filter(
    (inc) => inc.camera_id && cameraCoords.has(inc.camera_id),
  );

  return (
    <div className="flex flex-col h-full" style={{ height: 'calc(100vh - 7rem)' }}>

      {/* ── Page header ── */}
      <div className="mb-4">
        <h1 className="text-2xl font-bold text-text-primary">Monitoring Map</h1>
        <p className="text-text-secondary text-sm mt-0.5">
          Camera locations, active incident markers, and restricted zones
        </p>
      </div>

      {/* ── Demo notice banner ── */}
      <div className="flex items-center gap-2 mb-3 px-3 py-2 rounded-lg border border-accent-amber/40 bg-accent-amber/10 text-accent-amber text-sm font-medium">
        <Info size={15} className="shrink-0" />
        DEMO MODE — Locations shown are illustrative demo coordinates from the database.
      </div>

      {/* ── Legend ── */}
      <div className="flex flex-wrap items-center gap-4 mb-3 text-xs text-text-secondary">
        <span className="font-semibold text-text-primary">Legend:</span>
        {[
          { label: 'Online',  color: '#00ff9d' },
          { label: 'Offline', color: '#ff3b3b' },
          { label: 'Maintenance', color: '#ffb300' },
        ].map(({ label, color }) => (
          <span key={label} className="flex items-center gap-1.5">
            <span className="inline-block w-3 h-3 rounded-full" style={{ backgroundColor: color }} />
            Camera {label}
          </span>
        ))}
        <span className="ml-2 flex items-center gap-1.5">
          <span
            className="inline-block"
            style={{
              width: 10, height: 10, background: '#ff3b3b',
              transform: 'rotate(45deg)', opacity: 0.9,
            }}
          />
          Incident (diamond, severity-coloured)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-3 h-2 rounded-sm" style={{ backgroundColor: 'rgba(255,179,0,0.35)', border: '1px solid #ffb300' }} />
          Restricted Zone
        </span>
      </div>

      {/* ── Map + sidebar row ── */}
      <div className="flex flex-1 gap-3 min-h-0">

        {/* ── Leaflet map ── */}
        <div
          className={clsx(
            'flex-1 rounded-xl overflow-hidden border border-border',
            'transition-all duration-300',
          )}
          style={{ minHeight: 400 }}
        >
          <MapContainer
            style={{ width: '100%', height: '100%' }}
            center={mapCenter}
            zoom={14}
            scrollWheelZoom
          >
            <MapInitializer center={mapCenter} />

            {/* OpenStreetMap tiles */}
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />

            {/* ── Camera markers ── */}
            {cameras.map((cam) => {
              const coords = cameraCoords.get(cam.id);
              if (!coords) return null;
              const color = cameraStatusColor(cam.status);
              return (
                <CircleMarker
                  key={cam.id}
                  center={coords}
                  radius={9}
                  pathOptions={{
                    fillColor: color,
                    fillOpacity: 0.85,
                    color: color,
                    weight: 2,
                  }}
                  eventHandlers={{ click: () => openCamera(cam) }}
                >
                  <Tooltip direction="top" offset={[0, -10]}>
                    <span className="text-xs font-medium">
                      📹 {cam.name} — {cam.status}
                    </span>
                  </Tooltip>
                </CircleMarker>
              );
            })}

            {/* ── Incident markers (DivIcon diamond) ── */}
            {incidentsWithCoords.map((inc) => {
              const camCoords = cameraCoords.get(inc.camera_id!);
              if (!camCoords) return null;
              // Offset incident markers slightly so they don't overlap camera circles
              const offset: [number, number] = [camCoords[0] + 0.0005, camCoords[1] + 0.0005];
              const color = incidentSeverityColor(inc.severity);

              return (
                <CircleMarker
                  key={inc.id}
                  center={offset}
                  radius={7}
                  pathOptions={{
                    fillColor: color,
                    fillOpacity: 0.9,
                    color: '#0a0d14',
                    weight: 1.5,
                    // Dashed outline distinguishes incidents from cameras
                    dashArray: '3 2',
                  }}
                  eventHandlers={{ click: () => openIncident(inc) }}
                >
                  <Tooltip direction="top" offset={[0, -8]}>
                    <span className="text-xs">
                      ⚠ {inc.title} [{inc.severity}]
                    </span>
                  </Tooltip>
                </CircleMarker>
              );
            })}

            {/* ── Restricted zone polygons ── */}
            {/* zones come from camera.restricted_zones if present in the response */}
            {cameras.map((cam) => {
              const coords = cameraCoords.get(cam.id);
              if (!coords) return null;
              // The Camera type may carry restricted_zones if the backend populates it
              const zones: Array<{ id: string; name: string; polygon_coords: number[][] }> =
                // eslint-disable-next-line @typescript-eslint/no-explicit-any
                (cam as any).restricted_zones ?? [];
              return zones.map((zone) => {
                if (!zone.polygon_coords?.length) return null;
                // polygon_coords are relative [x,y] pixel coords (0-1 or pixel).
                // We normalise them into small lat/lng offsets around the camera coords.
                const latRange = 0.0015; // ~165 m span
                const lngRange = 0.0015;
                const polyLatLngs = zone.polygon_coords.map(([x, y]) => {
                  const normX = typeof x === 'number' ? Math.min(Math.max(x, 0), 1) : 0.5;
                  const normY = typeof y === 'number' ? Math.min(Math.max(y, 0), 1) : 0.5;
                  return [
                    coords[0] + (normY - 0.5) * latRange,
                    coords[1] + (normX - 0.5) * lngRange,
                  ] as [number, number];
                });
                return (
                  <Polygon
                    key={zone.id}
                    positions={polyLatLngs}
                    pathOptions={{
                      fillColor: '#ffb300',
                      fillOpacity: 0.2,
                      color: '#ffb300',
                      weight: 1.5,
                      dashArray: '4 3',
                    }}
                  >
                    <Tooltip sticky>
                      <span className="text-xs">🚫 {zone.name}</span>
                    </Tooltip>
                  </Polygon>
                );
              });
            })}
          </MapContainer>
        </div>

        {/* ── Detail sidebar ── */}
        {selectedItem && (
          <div
            className={clsx(
              'w-80 shrink-0 flex flex-col',
              'rounded-xl border border-border bg-bg-secondary',
              'shadow-[0_4px_24px_0_rgba(0,0,0,0.6)]',
              'overflow-y-auto',
            )}
            style={{ maxHeight: '100%' }}
          >
            {/* Panel header */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-border shrink-0">
              <div className="flex items-center gap-2 text-text-primary font-semibold text-sm">
                {selectedItem.kind === 'camera' ? (
                  <Camera size={15} className="text-accent-cyan shrink-0" />
                ) : (
                  <AlertTriangle size={15} className="text-accent-amber shrink-0" />
                )}
                {selectedItem.kind === 'camera' ? 'Camera Detail' : 'Incident Detail'}
              </div>
              <button
                onClick={closePanel}
                className="p-1 rounded text-text-secondary hover:text-text-primary hover:bg-bg-hover transition-colors"
                aria-label="Close panel"
              >
                <X size={16} />
              </button>
            </div>

            {/* Panel body */}
            <div className="flex-1 p-4 space-y-3">
              {selectedItem.kind === 'camera' && (
                <CameraDetailContent
                  camera={selectedItem.camera}
                  location={selectedItem.location}
                />
              )}
              {selectedItem.kind === 'incident' && (
                <IncidentDetailContent
                  incident={selectedItem.incident}
                  camera={selectedItem.camera}
                />
              )}
            </div>
          </div>
        )}

        {/* ── Empty-state hint when panel is closed ── */}
        {!selectedItem && (
          <div
            className={clsx(
              'w-64 shrink-0 flex flex-col items-center justify-center',
              'rounded-xl border border-border border-dashed bg-bg-secondary/50',
              'text-text-secondary text-xs text-center px-4 py-6 gap-2',
            )}
          >
            <Layers size={22} className="text-text-muted" />
            <p>Click a camera or incident marker on the map to view details here.</p>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Camera detail panel content ───────────────────────────────────────────────

function CameraDetailContent({
  camera,
  location,
}: {
  camera: CameraType;
  location: Location | null;
}) {
  const statusColor = getStatusColor(camera.status);

  return (
    <>
      {/* Status indicator */}
      <div className="flex items-center gap-2">
        <span
          className="w-2.5 h-2.5 rounded-full shrink-0"
          style={{ backgroundColor: statusColor, boxShadow: `0 0 6px ${statusColor}` }}
        />
        <StatusBadge status={camera.status.toLowerCase()} />
      </div>

      {/* Name */}
      <div>
        <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Name</p>
        <p className="text-sm font-semibold text-text-primary">{camera.name}</p>
      </div>

      {/* Type */}
      <Row label="Type" value={camera.camera_type} />

      {/* Location */}
      {location && (
        <div>
          <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Location</p>
          <div className="flex items-start gap-1.5">
            <MapPin size={12} className="mt-0.5 shrink-0 text-accent-cyan" />
            <div>
              <p className="text-sm text-text-primary">{location.name}</p>
              {location.address && (
                <p className="text-xs text-text-secondary">{location.address}</p>
              )}
              {location.latitude != null && location.longitude != null && (
                <p className="text-xs text-text-muted">
                  {location.latitude.toFixed(5)}, {location.longitude.toFixed(5)}
                </p>
              )}
            </div>
          </div>
        </div>
      )}
      {!location && camera.location_id && (
        <Row label="Location ID" value={camera.location_id} />
      )}

      {/* Stream URL */}
      {camera.stream_url && (
        <div>
          <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Stream URL</p>
          <p className="text-xs font-mono text-text-secondary break-all">{camera.stream_url}</p>
        </div>
      )}

      {/* Resolution / FPS */}
      {(camera.resolution || camera.fps) && (
        <div className="flex gap-4">
          {camera.resolution && <Row label="Resolution" value={camera.resolution} />}
          {camera.fps != null && <Row label="FPS" value={String(camera.fps)} />}
        </div>
      )}

      {/* Recording */}
      <Row
        label="Recording"
        value={camera.is_recording ? '● Active' : '○ Inactive'}
        valueClass={camera.is_recording ? 'text-accent-green' : 'text-text-secondary'}
      />

      {/* Last heartbeat */}
      {camera.last_heartbeat && (
        <Row
          label="Last Heartbeat"
          value={formatTimestamp(camera.last_heartbeat, 'relative')}
        />
      )}

      {/* Registered */}
      <Row label="Registered" value={formatTimestamp(camera.created_at, 'full')} />
    </>
  );
}

// ── Incident detail panel content ─────────────────────────────────────────────

function IncidentDetailContent({
  incident,
  camera,
}: {
  incident: Incident;
  camera: CameraType | null;
}) {
  return (
    <>
      {/* Severity */}
      <div>
        <SeverityBadge severity={incident.severity} />
      </div>

      {/* ID */}
      <div>
        <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Incident ID</p>
        <p className="text-xs font-mono text-text-primary">{incident.id}</p>
      </div>

      {/* Title */}
      <div>
        <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Title</p>
        <p className="text-sm font-semibold text-text-primary">{incident.title}</p>
      </div>

      {/* Category */}
      <Row label="Category" value={incident.category.replace(/_/g, ' ')} />

      {/* Verification status */}
      <div>
        <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Status</p>
        <StatusBadge status={incident.verification_status.toLowerCase()} />
      </div>

      {/* Camera */}
      {camera && (
        <div>
          <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Camera</p>
          <div className="flex items-center gap-1.5">
            <Camera size={12} className="text-accent-cyan shrink-0" />
            <p className="text-sm text-text-primary">{camera.name}</p>
          </div>
        </div>
      )}
      {!camera && incident.camera_name && (
        <Row label="Camera" value={incident.camera_name} />
      )}

      {/* Location */}
      {incident.location_name && (
        <div className="flex items-center gap-1.5">
          <MapPin size={12} className="text-accent-cyan shrink-0 mt-0.5" />
          <Row label="Location" value={incident.location_name} />
        </div>
      )}

      {/* Confidence */}
      {incident.detection_confidence != null && (
        <Row
          label="Detection Confidence"
          value={`${(incident.detection_confidence * 100).toFixed(1)}%`}
        />
      )}

      {/* Timestamps */}
      <div className="flex items-start gap-1.5">
        <Clock size={12} className="text-text-muted mt-0.5 shrink-0" />
        <div className="flex-1">
          <Row label="Detected" value={formatTimestamp(incident.created_at, 'full')} />
          {incident.resolved_at && (
            <Row label="Resolved" value={formatTimestamp(incident.resolved_at, 'full')} />
          )}
        </div>
      </div>

      {/* Description */}
      {incident.description && (
        <div>
          <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">Description</p>
          <p className="text-xs text-text-secondary leading-relaxed">{incident.description}</p>
        </div>
      )}
    </>
  );
}

// ── Shared row helper ─────────────────────────────────────────────────────────

function Row({
  label,
  value,
  valueClass,
}: {
  label: string;
  value: string;
  valueClass?: string;
}) {
  return (
    <div>
      <p className="text-xs text-text-secondary uppercase tracking-wider mb-0.5">{label}</p>
      <p className={clsx('text-sm text-text-primary', valueClass)}>{value}</p>
    </div>
  );
}
