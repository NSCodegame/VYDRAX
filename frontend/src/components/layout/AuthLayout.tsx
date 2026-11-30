/**
 * VYDRAX AuthLayout — Full-screen split-panel auth wrapper.
 *
 * Left panel  : brand, tagline, animated threat-stat cards, decorative grid.
 * Right panel : scrollable form area (<Outlet />).
 * Mobile      : left panel collapses to a compact top bar.
 */

import { Outlet } from 'react-router-dom';
import { ShieldAlert, Camera, AlertTriangle, Activity, Lock } from 'lucide-react';

const STAT_CARDS = [
  { icon: Camera,        value: '247',    label: 'Cameras Active',      color: '#00ff9d' },
  { icon: AlertTriangle, value: '12',     label: 'Active Incidents',    color: '#ff6b35' },
  { icon: Activity,      value: '99.7%',  label: 'System Uptime',       color: '#00d4ff' },
  { icon: Lock,          value: '6',      label: 'Threat Categories',   color: '#ffb300' },
];

export function AuthLayout() {
  return (
    <div className="min-h-screen flex" style={{ backgroundColor: 'var(--color-bg-primary)' }}>

      {/* -- Left branding panel ----------------------------------------------- */}
      <div
        className="hidden lg:flex lg:w-[52%] xl:w-[55%] flex-col justify-between p-10 relative overflow-hidden"
        style={{
          background: 'linear-gradient(135deg, #0a0d14 0%, #0d1829 50%, #091420 100%)',
          borderRight: '1px solid var(--color-border)',
        }}
      >
        {/* Decorative grid overlay */}
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            backgroundImage:
              'linear-gradient(rgba(0,255,157,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(0,255,157,0.03) 1px, transparent 1px)',
            backgroundSize: '48px 48px',
          }}
        />

        {/* Radial glow — top-left */}
        <div
          className="pointer-events-none absolute -top-32 -left-32 w-[520px] h-[520px] rounded-full"
          style={{
            background: 'radial-gradient(circle, rgba(0,255,157,0.08) 0%, transparent 70%)',
          }}
        />

        {/* Radial glow — bottom-right */}
        <div
          className="pointer-events-none absolute -bottom-24 -right-24 w-[400px] h-[400px] rounded-full"
          style={{
            background: 'radial-gradient(circle, rgba(0,212,255,0.06) 0%, transparent 70%)',
          }}
        />

        {/* Top: logo + wordmark */}
        <div className="relative flex items-center gap-3">
          <div
            className="flex items-center justify-center w-10 h-10 rounded-lg shrink-0"
            style={{
              backgroundColor: 'rgba(0,255,157,0.12)',
              border: '1px solid rgba(0,255,157,0.3)',
              boxShadow: '0 0 16px rgba(0,255,157,0.2)',
            }}
          >
            <ShieldAlert size={22} style={{ color: 'var(--color-accent-green)' }} strokeWidth={1.75} />
          </div>
          <span
            className="text-xl font-bold tracking-tight"
            style={{ color: 'var(--color-text-primary)', letterSpacing: '-0.04em' }}
          >
            VYDRAX
          </span>
        </div>

        {/* Centre: hero copy */}
        <div className="relative flex flex-col gap-6">
          {/* Eyebrow */}
          <div
            className="inline-flex items-center gap-2 self-start px-3 py-1 rounded-full text-xs font-medium"
            style={{
              backgroundColor: 'rgba(0,255,157,0.08)',
              border: '1px solid rgba(0,255,157,0.2)',
              color: 'var(--color-accent-green)',
            }}
          >
            <span className="inline-block w-1.5 h-1.5 rounded-full bg-current animate-pulse" />
            Live threat monitoring active
          </div>

          <div>
            <h2
              className="text-4xl xl:text-5xl font-bold leading-tight"
              style={{ color: 'var(--color-text-primary)', letterSpacing: '-0.03em' }}
            >
              Tactical
              <br />
              Surveillance
              <br />
              <span style={{ color: 'var(--color-accent-green)' }}>Intelligence.</span>
            </h2>
            <p
              className="mt-4 text-base leading-relaxed max-w-sm"
              style={{ color: 'var(--color-text-secondary)' }}
            >
              AI-powered threat detection, real-time incident management, and
              automated emergency response — unified in one platform.
            </p>
          </div>

          {/* Stat cards */}
          <div className="grid grid-cols-2 gap-3 max-w-sm">
            {STAT_CARDS.map(({ icon: Icon, value, label, color }) => (
              <div
                key={label}
                className="flex items-center gap-3 rounded-xl p-3"
                style={{
                  backgroundColor: 'rgba(255,255,255,0.03)',
                  border: '1px solid rgba(255,255,255,0.07)',
                }}
              >
                <div
                  className="flex items-center justify-center w-8 h-8 rounded-lg shrink-0"
                  style={{ backgroundColor: `${color}18`, border: `1px solid ${color}30` }}
                >
                  <Icon size={15} style={{ color }} strokeWidth={1.75} />
                </div>
                <div>
                  <p className="text-sm font-bold leading-none" style={{ color: 'var(--color-text-primary)' }}>
                    {value}
                  </p>
                  <p className="text-xs mt-0.5 leading-none" style={{ color: 'var(--color-text-muted)' }}>
                    {label}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Bottom: compliance note */}
        <p className="relative text-xs" style={{ color: 'var(--color-text-muted)' }}>
          Decision-support only — all detections require operator verification (R13.6)
        </p>
      </div>

      {/* -- Right form panel -------------------------------------------------- */}
      <div
        className="flex-1 flex flex-col items-center justify-center p-6 sm:p-10 overflow-y-auto"
        style={{
          backgroundImage: 'radial-gradient(ellipse 60% 50% at 50% 0%, rgba(0,255,157,0.04) 0%, transparent 70%)',
        }}
      >
        {/* Mobile-only compact branding */}
        <div className="lg:hidden flex items-center gap-2 mb-8 self-start">
          <div
            className="flex items-center justify-center w-8 h-8 rounded-lg"
            style={{
              backgroundColor: 'rgba(0,255,157,0.12)',
              border: '1px solid rgba(0,255,157,0.25)',
            }}
          >
            <ShieldAlert size={18} style={{ color: 'var(--color-accent-green)' }} strokeWidth={1.75} />
          </div>
          <span className="text-base font-bold" style={{ color: 'var(--color-text-primary)', letterSpacing: '-0.03em' }}>
            VYDRAX
          </span>
        </div>

        {/* Form card */}
        <div
          className="w-full max-w-sm"
          style={{
            backgroundColor: 'var(--color-bg-secondary)',
            border: '1px solid var(--color-border)',
            borderRadius: 'var(--radius-2xl)',
            boxShadow: '0 8px 32px rgba(0,0,0,0.6)',
          }}
        >
          <div className="p-7 sm:p-8">
            <Outlet />
          </div>
        </div>

        {/* Footer */}
        <p className="mt-6 text-xs text-center" style={{ color: 'var(--color-text-muted)' }}>
          Secure access — authorised personnel only
        </p>
      </div>
    </div>
  );
}
