import React, { Suspense } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from './contexts/AuthContext';
import { AppLayout } from './components/layout/AppLayout';
import { AuthLayout } from './components/layout/AuthLayout';

// Auth pages — public
const LoginPage = React.lazy(() => import('./pages/auth/LoginPage').then(m => ({ default: m.LoginPage })));
const ForgotPasswordPage = React.lazy(() => import('./pages/auth/ForgotPasswordPage').then(m => ({ default: m.ForgotPasswordPage })));

// Protected pages — lazy loaded
const DashboardPage = React.lazy(() => import('./pages/DashboardPage').then(m => ({ default: m.DashboardPage })));
const LiveSurveillancePage = React.lazy(() => import('./pages/LiveSurveillancePage').then(m => ({ default: m.LiveSurveillancePage })));
const CameraManagementPage = React.lazy(() => import('./pages/CameraManagementPage').then(m => ({ default: m.CameraManagementPage })));
const AIDetectionCentrePage = React.lazy(() => import('./pages/AIDetectionCentrePage').then(m => ({ default: m.AIDetectionCentrePage })));
const ThreatIntelligencePage = React.lazy(() => import('./pages/ThreatIntelligencePage').then(m => ({ default: m.ThreatIntelligencePage })));
const ActiveIncidentsPage = React.lazy(() => import('./pages/ActiveIncidentsPage').then(m => ({ default: m.ActiveIncidentsPage })));
const IncidentDetailPage = React.lazy(() => import('./pages/IncidentDetailPage'));
const IncidentHistoryPage = React.lazy(() => import('./pages/IncidentHistoryPage').then(m => ({ default: m.IncidentHistoryPage })));
const EmergencyResponsePage = React.lazy(() => import('./pages/EmergencyResponsePage').then(m => ({ default: m.EmergencyResponsePage })));
const NotificationCentrePage = React.lazy(() => import('./pages/NotificationCentrePage').then(m => ({ default: m.NotificationCentrePage })));
const ChatbotPage = React.lazy(() => import('./pages/ChatbotPage').then(m => ({ default: m.ChatbotPage })));
const MonitoringMapPage = React.lazy(() => import('./pages/MonitoringMapPage').then(m => ({ default: m.MonitoringMapPage })));
const AnalyticsPage = React.lazy(() => import('./pages/AnalyticsPage').then(m => ({ default: m.AnalyticsPage })));
const AfterActionReportsPage = React.lazy(() => import('./pages/AfterActionReportsPage').then(m => ({ default: m.AfterActionReportsPage })));
const OrganisationManagementPage = React.lazy(() => import('./pages/OrganisationManagementPage').then(m => ({ default: m.OrganisationManagementPage })));
const UserManagementPage = React.lazy(() => import('./pages/UserManagementPage').then(m => ({ default: m.UserManagementPage })));
const SystemSettingsPage = React.lazy(() => import('./pages/SystemSettingsPage').then(m => ({ default: m.SystemSettingsPage })));
const AuditLogsPage = React.lazy(() => import('./pages/AuditLogsPage').then(m => ({ default: m.AuditLogsPage })));

function PageLoader() {
  return (
    <div className="flex h-full items-center justify-center min-h-[200px]">
      <div className="flex flex-col items-center gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-accent-green border-t-transparent" />
        <p className="text-sm text-text-secondary">Loading…</p>
      </div>
    </div>
  );
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center bg-bg-primary">
        <div className="flex flex-col items-center gap-3">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-accent-green border-t-transparent" />
          <p className="text-sm text-text-secondary">Authenticating…</p>
        </div>
      </div>
    );
  }
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        {/* Root redirect */}
        <Route path="/" element={<Navigate to="/dashboard" replace />} />

        {/* Public routes — wrapped in AuthLayout (split-screen) */}
        <Route element={<AuthLayout />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        </Route>

        {/* Protected routes — nested under AppLayout */}
        <Route
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/surveillance" element={<LiveSurveillancePage />} />
          <Route path="/cameras" element={<CameraManagementPage />} />
          <Route path="/detection" element={<AIDetectionCentrePage />} />
          <Route path="/threats" element={<ThreatIntelligencePage />} />
          <Route path="/incidents" element={<ActiveIncidentsPage />} />
          <Route path="/incidents/:id" element={<IncidentDetailPage />} />
          <Route path="/history" element={<IncidentHistoryPage />} />
          <Route path="/emergency" element={<EmergencyResponsePage />} />
          <Route path="/notifications" element={<NotificationCentrePage />} />
          <Route path="/chatbot" element={<ChatbotPage />} />
          <Route path="/map" element={<MonitoringMapPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/after-action" element={<AfterActionReportsPage />} />
          <Route path="/organisation" element={<OrganisationManagementPage />} />
          <Route path="/users" element={<UserManagementPage />} />
          <Route path="/settings" element={<SystemSettingsPage />} />
          <Route path="/audit" element={<AuditLogsPage />} />
        </Route>

        {/* Catch-all ? dashboard */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  );
}
