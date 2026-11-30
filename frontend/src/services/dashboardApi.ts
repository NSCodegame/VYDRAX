import api from './api';
import type { DashboardOverview, AnalyticsData } from '../types';

export const dashboardApi = {
  /** GET /api/dashboard/overview */
  getOverview: (): Promise<DashboardOverview> =>
    api.get('/api/dashboard/overview').then((r) => r.data),

  /** GET /api/dashboard/analytics */
  getAnalytics: (params?: Record<string, unknown>): Promise<AnalyticsData> =>
    api.get('/api/dashboard/analytics', { params }).then((r) => r.data),
};
