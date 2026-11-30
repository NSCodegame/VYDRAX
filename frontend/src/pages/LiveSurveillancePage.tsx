/**
 * LiveSurveillancePage — VYDRAX Platform
 *
 * Camera grid with health indicators, video upload panel (drag-and-drop +
 * progress bar), HTML5 video playback, and a demo stream placeholder for
 * cameras without a live stream URL.
 */

import React, { useCallback, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Camera as CameraIcon,
  Upload,
  Play,
  RefreshCw,
  Video as VideoIcon,
  Wifi,
  WifiOff,
  Wrench,
  AlertTriangle,
  X,
  FileVideo,
  CheckCircle2,
  Loader2,
} from 'lucide-react';
import { clsx } from 'clsx';

import { camerasApi } from '../services/camerasApi';
import { videosApi } from '../services/videosApi';
import { Card } from '../components/ui/Card';
import { Badge, StatusBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Spinner } from '../components/ui/Spinner';
import { toast } from '../components/ui/Toast';
import {
  statusDotClass,
  getStatusTextClass,
  getStatusBgClass,
} from '../utils/severity';
import type {
  Camera,
  CameraStatus,
  VideoStatusResponse,
} from '../types';
import { VideoStatus } from '../types';

// ─── Constants ─────────────────────────────────────────────────────────────

const ACCEPTED_MIME = ['video/mp4', 'video/x-msvideo', 'video/webm'];
const ACCEPTED_EXTS = '.mp4,.avi,.webm';
const REFRESH_INTERVAL = 10_000; // 10 s

// ─── Status icon helper ─────────────────────────────────────────────────────

function CameraStatusIcon({ status }: { status: CameraStatus | string }) {
  const s = status?.toUpperCase();
  if (s === 'ONLINE')      return <Wifi size={12} className="text-accent-green" />;
  if (s === 'OFFLINE')     return <WifiOff size={12} className="text-accent-red" />;
  if (s === 'MAINTENANCE') return <Wrench size={12} className="text-accent-amber" />;
  return <AlertTriangle size={12} className="text-accent-red" />;
}

// ─── Demo stream placeholder ────────────────────────────────────────────────

function DemoStreamPlaceholder({ cameraName }: { cameraName: string }) {
  return (
    <div className="relative flex flex-col items-center justify-center w-full aspect-video bg-bg-primary rounded-lg border border-border overflow-hidden select-none">
      {/* scanline grid overlay */}
      <div
        className="absolute inset-0 opacity-[0.04] pointer-events-none"
        style={{
          backgroundImage:
            'repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0,255,157,0.6) 2px, rgba(0,255,157,0.6) 3px)',
        }}
      />
      {/* corner brackets */}
      <span className="absolute top-2 left-2 w-4 h-4 border-t border-l border-accent-green/40" />
      <span className="absolute top-2 right-2 w-4 h-4 border-t border-r border-accent-green/40" />
      <span className="absolute bottom-2 left-2 w-4 h-4 border-b border-l border-accent-green/40" />
      <span className="absolute bottom-2 right-2 w-4 h-4 border-b border-r border-accent-green/40" />

      <CameraIcon size={28} className="text-text-muted mb-2" />
      <p className="text-[10px] font-mono tracking-widest text-accent-green/60 uppercase">
        Demo Stream
      </p>
      <p className="text-[9px] text-text-muted mt-0.5 truncate max-w-[90%] text-center">
        {cameraName}
      </p>
    </div>
  );
}

// ─── Camera card ────────────────────────────────────────────────────────────

interface CameraCardProps {
  camera: Camera;
}

function CameraCard({ camera }: CameraCardProps) {
  const dotClass = statusDotClass(camera.status);

  // Calculate a rough "uptime" label from last_heartbeat
  const uptimeLabel = React.useMemo(() => {
    if (!camera.last_heartbeat) return null;
    const diff = Date.now() - new Date(camera.last_heartbeat).getTime();
    const mins = Math.floor(diff / 60_000);
    if (mins < 60) return `${mins}m`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h`;
    return `${Math.floor(hrs / 24)}d`;
  }, [camera.last_heartbeat]);

  return (
    <Card padding="none" hoverable className="flex flex-col overflow-hidden">
      {/* Stream preview */}
      <div className="relative">
        {camera.stream_url && camera.status === 'ONLINE' ? (
          <video
            className="w-full aspect-video object-cover bg-bg-primary rounded-t-xl"
            src={camera.stream_url}
            autoPlay
            muted
            playsInline
            onError={(e) => {
              // fall back to placeholder if the stream can't load
              (e.currentTarget as HTMLVideoElement).style.display = 'none';
            }}
          />
        ) : (
          <div className="rounded-t-xl overflow-hidden">
            <DemoStreamPlaceholder cameraName={camera.name} />
          </div>
        )}

        {/* Live indicator pill */}
        <div className="absolute top-2 left-2 flex items-center gap-1 px-1.5 py-0.5 rounded bg-bg-primary/80 backdrop-blur-sm border border-border">
          <span className={clsx('w-1.5 h-1.5 rounded-full', dotClass, camera.status === 'ONLINE' && 'animate-pulse')} />
          <span className="text-[9px] font-mono tracking-widest text-text-secondary uppercase">
            {camera.status}
          </span>
        </div>

        {/* Recording dot */}
        {camera.is_recording && (
          <div className="absolute top-2 right-2 flex items-center gap-1 px-1.5 py-0.5 rounded bg-accent-red/20 border border-accent-red/40">
            <span className="w-1.5 h-1.5 rounded-full bg-accent-red animate-pulse" />
            <span className="text-[9px] font-mono text-accent-red uppercase tracking-widest">REC</span>
          </div>
        )}
      </div>

      {/* Card body */}
      <div className="p-3 flex flex-col gap-2 flex-1">
        {/* Name + status badge */}
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="text-sm font-semibold text-text-primary truncate leading-tight">
              {camera.name}
            </p>
            {camera.location_name && (
              <p className="text-xs text-text-muted mt-0.5 truncate">{camera.location_name}</p>
            )}
          </div>
          <StatusBadge status={camera.status.toLowerCase()} className="shrink-0 mt-0.5" />
        </div>

        {/* Stream type */}
        <div className="flex items-center gap-1.5">
          <VideoIcon size={11} className="text-text-muted shrink-0" />
          <span className="text-xs text-text-secondary font-mono">{camera.camera_type}</span>
        </div>

        {/* Health metrics */}
        <div className="flex flex-wrap gap-x-3 gap-y-1 pt-1 border-t border-border">
          {camera.fps != null && (
            <span className="text-[11px] text-text-secondary">
              <span className="text-text-muted">FPS </span>
              <span className={getStatusTextClass(camera.status)}>{camera.fps}</span>
            </span>
          )}
          {camera.resolution && (
            <span className="text-[11px] text-text-secondary">
              <span className="text-text-muted">RES </span>
              <span className="text-text-primary font-mono">{camera.resolution}</span>
            </span>
          )}
          {uptimeLabel && (
            <span className="text-[11px] text-text-secondary">
              <span className="text-text-muted">UP </span>
              <span className="text-accent-cyan">{uptimeLabel}</span>
            </span>
          )}
        </div>

        {/* Status icon row */}
        <div className="flex items-center gap-1.5 mt-auto">
          <CameraStatusIcon status={camera.status} />
          <span className={clsx('text-[10px] font-mono uppercase tracking-wider', getStatusTextClass(camera.status))}>
            {camera.status === 'ONLINE' ? 'Signal OK' : camera.status === 'OFFLINE' ? 'No Signal' : camera.status === 'MAINTENANCE' ? 'In Maintenance' : 'Error'}
          </span>
        </div>
      </div>
    </Card>
  );
}

// ─── Upload progress bar ─────────────────────────────────────────────────────

function ProgressBar({ value }: { value: number }) {
  return (
    <div className="w-full h-1.5 rounded-full bg-bg-hover overflow-hidden">
      <div
        className="h-full rounded-full bg-accent-green transition-all duration-200"
        style={{ width: `${value}%` }}
      />
    </div>
  );
}

// ─── Video row ───────────────────────────────────────────────────────────────

interface VideoRowProps {
  video: VideoStatusResponse;
  onPlay: (video: VideoStatusResponse) => void;
}

function VideoRow({ video, onPlay }: VideoRowProps) {
  const statusTextCls = getStatusTextClass(video.status);
  const isCompleted = video.status === VideoStatus.COMPLETED;
  const isFailed   = video.status === VideoStatus.FAILED;
  const isActive   = video.status === VideoStatus.PROCESSING;

  return (
    <div className="flex items-center gap-3 py-2.5 px-3 rounded-lg bg-bg-hover/40 hover:bg-bg-hover transition-colors border border-border/50">
      {/* File icon */}
      <div className={clsx('shrink-0 p-1.5 rounded-md', isCompleted ? 'bg-accent-green/10' : isFailed ? 'bg-accent-red/10' : 'bg-bg-tertiary')}>
        <FileVideo size={14} className={isCompleted ? 'text-accent-green' : isFailed ? 'text-accent-red' : 'text-text-muted'} />
      </div>

      {/* Name + progress */}
      <div className="flex-1 min-w-0">
        <p className="text-xs font-medium text-text-primary truncate">{video.filename}</p>
        <div className="flex items-center gap-2 mt-1">
          <StatusBadge status={video.status.toLowerCase()} />
          {isActive && (
            <div className="flex-1 max-w-[120px]">
              <ProgressBar value={video.progress} />
            </div>
          )}
          {isActive && (
            <span className="text-[10px] text-text-muted font-mono">{video.progress}%</span>
          )}
        </div>
      </div>

      {/* Play button for completed videos */}
      {isCompleted && (
        <button
          onClick={() => onPlay(video)}
          className="shrink-0 p-1.5 rounded-md bg-accent-green/10 hover:bg-accent-green/20 border border-accent-green/30 text-accent-green transition-colors"
          title="Play video"
          aria-label={`Play ${video.filename}`}
        >
          <Play size={13} fill="currentColor" />
        </button>
      )}

      {/* Processing spinner */}
      {isActive && (
        <Spinner size="xs" className="shrink-0" />
      )}
    </div>
  );
}

// ─── Video player modal ──────────────────────────────────────────────────────

interface VideoPlayerProps {
  video: VideoStatusResponse;
  onClose: () => void;
}

function VideoPlayerModal({ video, onClose }: VideoPlayerProps) {
  // Build a probable stream URL — backend serves at /api/videos/{id}/stream
  const videoSrc = `/api/videos/${video.id}/stream`;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-bg-primary/90 backdrop-blur-sm p-4"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-3xl rounded-xl overflow-hidden border border-border shadow-[0_8px_32px_rgba(0,0,0,0.8)]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-2 px-4 py-2 bg-bg-secondary border-b border-border">
          <div className="flex items-center gap-2 min-w-0">
            <VideoIcon size={14} className="text-accent-cyan shrink-0" />
            <span className="text-sm text-text-primary truncate font-medium">{video.filename}</span>
          </div>
          <button
            onClick={onClose}
            className="shrink-0 p-1 rounded text-text-muted hover:text-text-primary hover:bg-bg-hover transition-colors"
            aria-label="Close video player"
          >
            <X size={16} />
          </button>
        </div>

        {/* HTML5 video element */}
        <video
          className="w-full bg-bg-primary"
          src={videoSrc}
          controls
          autoPlay
          playsInline
        >
          Your browser does not support the video element.
        </video>

        {/* Meta footer */}
        <div className="px-4 py-2 bg-bg-secondary border-t border-border flex items-center gap-3 flex-wrap">
          <StatusBadge status="completed" />
          {video.camera_id && (
            <span className="text-xs text-text-muted">
              Camera <span className="text-text-secondary font-mono">{video.camera_id}</span>
            </span>
          )}
          <span className="text-xs text-text-muted">
            Added {new Date(video.created_at).toLocaleDateString()}
          </span>
        </div>
      </div>
    </div>
  );
}

// ─── Upload panel ────────────────────────────────────────────────────────────

interface UploadPanelProps {
  cameras: Camera[];
  onUploadComplete: () => void;
}

function UploadPanel({ cameras, onUploadComplete }: UploadPanelProps) {
  const [isDragOver, setIsDragOver] = useState(false);
  const [uploading, setUploading]   = useState(false);
  const [progress, setProgress]     = useState(0);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedCamera, setSelectedCamera] = useState<string>('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const validateFile = (file: File): boolean => {
    if (!ACCEPTED_MIME.includes(file.type)) {
      toast.error('Unsupported file type', { description: 'Please upload MP4, AVI, or WebM files.' });
      return false;
    }
    return true;
  };

  const handleDrop = useCallback((e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file && validateFile(file)) setSelectedFile(file);
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && validateFile(file)) setSelectedFile(file);
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setUploading(true);
    setProgress(0);

    try {
      await videosApi.upload(
        selectedFile,
        selectedCamera || undefined,
        (pct) => setProgress(pct),
      );
      toast.success('Upload complete', { description: `${selectedFile.name} is queued for analysis.` });
      setSelectedFile(null);
      setProgress(0);
      if (fileInputRef.current) fileInputRef.current.value = '';
      onUploadComplete();
    } catch {
      toast.error('Upload failed', { description: 'The server could not accept the file.' });
      setProgress(0);
    } finally {
      setUploading(false);
    }
  };

  return (
    <Card padding="none">
      <div className="p-4 border-b border-border flex items-center gap-2">
        <Upload size={15} className="text-accent-cyan" />
        <h3 className="text-sm font-semibold text-text-primary">Upload Video for Analysis</h3>
      </div>

      <div className="p-4 flex flex-col gap-4">
        {/* Drag-and-drop zone */}
        <div
          role="button"
          tabIndex={0}
          aria-label="Drop video file here or click to browse"
          className={clsx(
            'relative flex flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-6 cursor-pointer transition-colors',
            isDragOver
              ? 'border-accent-green/60 bg-accent-green/5'
              : selectedFile
              ? 'border-accent-cyan/50 bg-accent-cyan/5'
              : 'border-border hover:border-border/80 hover:bg-bg-hover',
          )}
          onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click(); }}
        >
          {selectedFile ? (
            <>
              <CheckCircle2 size={24} className="text-accent-cyan" />
              <p className="text-sm text-text-primary font-medium text-center truncate max-w-full">
                {selectedFile.name}
              </p>
              <p className="text-xs text-text-muted">
                {(selectedFile.size / 1_048_576).toFixed(1)} MB
              </p>
              <button
                className="absolute top-2 right-2 p-0.5 rounded text-text-muted hover:text-text-primary"
                onClick={(e) => { e.stopPropagation(); setSelectedFile(null); if (fileInputRef.current) fileInputRef.current.value = ''; }}
                aria-label="Remove selected file"
              >
                <X size={14} />
              </button>
            </>
          ) : (
            <>
              <FileVideo size={28} className="text-text-muted" />
              <p className="text-sm text-text-secondary text-center">
                Drag &amp; drop a video file here, or <span className="text-accent-cyan underline">browse</span>
              </p>
              <p className="text-xs text-text-muted">MP4, AVI, WebM</p>
            </>
          )}
        </div>

        {/* Hidden file input */}
        <input
          ref={fileInputRef}
          type="file"
          accept={ACCEPTED_EXTS}
          className="hidden"
          onChange={handleFileChange}
          aria-hidden="true"
        />

        {/* Optional camera association */}
        <div className="flex flex-col gap-1.5">
          <label htmlFor="upload-camera" className="text-xs text-text-secondary">
            Associate with camera <span className="text-text-muted">(optional)</span>
          </label>
          <select
            id="upload-camera"
            value={selectedCamera}
            onChange={(e) => setSelectedCamera(e.target.value)}
            className="w-full px-3 py-2 rounded-md bg-bg-hover border border-border text-sm text-text-primary focus:outline-none focus:border-accent-cyan/50 transition-colors"
          >
            <option value="">— No camera —</option>
            {cameras.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>

        {/* Progress bar (shown while uploading) */}
        {uploading && (
          <div className="flex flex-col gap-1.5">
            <div className="flex justify-between items-center">
              <span className="text-xs text-text-muted">Uploading…</span>
              <span className="text-xs text-text-secondary font-mono">{progress}%</span>
            </div>
            <ProgressBar value={progress} />
          </div>
        )}

        {/* Upload button */}
        <Button
          variant="primary"
          className="w-full"
          disabled={!selectedFile || uploading}
          loading={uploading}
          onClick={handleUpload}
        >
          {uploading ? 'Uploading…' : 'Upload &amp; Analyse'}
        </Button>
      </div>
    </Card>
  );
}

// ─── Main page ───────────────────────────────────────────────────────────────

export function LiveSurveillancePage() {
  const queryClient = useQueryClient();
  const [activeVideo, setActiveVideo] = useState<VideoStatusResponse | null>(null);

  // ── Camera data (auto-refresh every 10 s) ──────────────────────────────
  const {
    data: cameraData,
    isLoading: camerasLoading,
    isError: camerasError,
    refetch: refetchCameras,
    isFetching: camerasFetching,
  } = useQuery({
    queryKey: ['cameras'],
    queryFn: () => camerasApi.list(),
    refetchInterval: REFRESH_INTERVAL,
    staleTime: 5_000,
  });

  const cameras: Camera[] = cameraData?.cameras ?? [];

  // ── Video list (auto-refresh every 10 s) ───────────────────────────────
  const {
    data: videoData,
    isLoading: videosLoading,
    refetch: refetchVideos,
  } = useQuery({
    queryKey: ['videos'],
    queryFn: () => videosApi.list({ page: 1, page_size: 20 }),
    refetchInterval: REFRESH_INTERVAL,
    staleTime: 5_000,
  });

  const videos: VideoStatusResponse[] = videoData?.videos ?? [];

  // Online / offline summary counts
  const onlineCount  = cameras.filter((c) => c.status === 'ONLINE').length;
  const offlineCount = cameras.filter((c) => c.status === 'OFFLINE').length;
  const errorCount   = cameras.filter((c) => c.status === 'ERROR' || c.status === 'MAINTENANCE').length;

  const handleUploadComplete = () => {
    queryClient.invalidateQueries({ queryKey: ['videos'] });
    refetchVideos();
  };

  return (
    <div className="min-h-screen bg-bg-primary text-text-primary">
      {/* ── Page header ── */}
      <div className="px-6 pt-6 pb-4 border-b border-border bg-bg-secondary">
        <div className="flex items-start justify-between gap-4 max-w-screen-2xl mx-auto">
          <div>
            <h1 className="text-xl font-bold text-text-primary tracking-tight">Live Surveillance</h1>
            <p className="text-sm text-text-secondary mt-0.5">Real-time camera monitoring and video analysis</p>
          </div>

          {/* Summary pills */}
          <div className="flex items-center gap-2 flex-wrap justify-end">
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-accent-green/10 border border-accent-green/25 text-xs text-accent-green font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-accent-green animate-pulse" />
              {onlineCount} Online
            </div>
            {offlineCount > 0 && (
              <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-accent-red/10 border border-accent-red/25 text-xs text-accent-red font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-accent-red" />
                {offlineCount} Offline
              </div>
            )}
            {errorCount > 0 && (
              <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-accent-amber/10 border border-accent-amber/25 text-xs text-accent-amber font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-accent-amber" />
                {errorCount} Fault
              </div>
            )}

            {/* Refresh button */}
            <Button
              variant="ghost"
              size="sm"
              onClick={() => { refetchCameras(); refetchVideos(); }}
              title="Refresh now"
              aria-label="Refresh camera data"
            >
              <RefreshCw
                size={13}
                className={clsx('transition-transform', camerasFetching && 'animate-spin')}
              />
              Refresh
            </Button>
          </div>
        </div>
      </div>

      {/* ── Main content ── */}
      <div className="max-w-screen-2xl mx-auto px-6 py-6 flex flex-col gap-8">

        {/* ── Camera grid ── */}
        <section>
          <div className="flex items-center justify-between gap-2 mb-4">
            <h2 className="text-base font-semibold text-text-primary flex items-center gap-2">
              <CameraIcon size={16} className="text-accent-cyan" />
              Camera Grid
              {cameraData && (
                <Badge variant="default" className="font-mono">
                  {cameraData.total ?? cameras.length}
                </Badge>
              )}
            </h2>
          </div>

          {camerasLoading ? (
            <div className="flex items-center justify-center py-20">
              <Spinner size="lg" label="Loading cameras…" />
            </div>
          ) : camerasError ? (
            <div className="flex flex-col items-center justify-center py-16 gap-3">
              <AlertTriangle size={32} className="text-accent-red" />
              <p className="text-sm text-text-secondary">Failed to load cameras.</p>
              <Button variant="outline" size="sm" onClick={() => refetchCameras()}>
                <RefreshCw size={13} /> Retry
              </Button>
            </div>
          ) : cameras.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-20 gap-3 rounded-xl border border-dashed border-border bg-bg-secondary/40">
              <CameraIcon size={40} className="text-text-muted" />
              <p className="text-sm text-text-secondary">No cameras registered yet.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
              {cameras.map((camera) => (
                <CameraCard key={camera.id} camera={camera} />
              ))}
            </div>
          )}
        </section>

        {/* ── Video upload + video list ── */}
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">

          {/* Upload panel (2 cols on large) */}
          <div className="lg:col-span-2">
            <UploadPanel cameras={cameras} onUploadComplete={handleUploadComplete} />
          </div>

          {/* Video list (3 cols on large) */}
          <div className="lg:col-span-3">
            <Card padding="none">
              <div className="p-4 border-b border-border flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <VideoIcon size={15} className="text-accent-cyan" />
                  <h3 className="text-sm font-semibold text-text-primary">Uploaded Videos</h3>
                  {videoData && (
                    <Badge variant="default" className="font-mono">{videoData.total ?? videos.length}</Badge>
                  )}
                </div>
                {videosLoading && <Spinner size="xs" label="Refreshing videos…" />}
              </div>

              <div className="p-3 flex flex-col gap-2 max-h-[480px] overflow-y-auto">
                {videosLoading && videos.length === 0 ? (
                  <div className="flex items-center justify-center py-12">
                    <Spinner size="md" label="Loading videos…" />
                  </div>
                ) : videos.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-12 gap-2">
                    <FileVideo size={32} className="text-text-muted" />
                    <p className="text-sm text-text-secondary">No videos uploaded yet.</p>
                    <p className="text-xs text-text-muted">Use the upload panel to add a video for AI analysis.</p>
                  </div>
                ) : (
                  videos.map((video) => (
                    <VideoRow
                      key={video.id}
                      video={video}
                      onPlay={(v) => setActiveVideo(v)}
                    />
                  ))
                )}
              </div>
            </Card>
          </div>
        </div>
      </div>

      {/* ── Video player modal ── */}
      {activeVideo && (
        <VideoPlayerModal
          video={activeVideo}
          onClose={() => setActiveVideo(null)}
        />
      )}
    </div>
  );
}

export default LiveSurveillancePage;
