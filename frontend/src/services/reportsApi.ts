import api from './api';

export const reportsApi = {
  /**
   * GET /api/reports/incidents
   * Returns a Blob (CSV or PDF depending on format param).
   */
  downloadIncidentReport: (params?: Record<string, unknown>): Promise<Blob> =>
    api
      .get('/api/reports/incidents', { params, responseType: 'blob' })
      .then((r) => r.data as Blob),

  /**
   * GET /api/reports/{id}/pdf
   * Returns a Blob (PDF).
   */
  downloadIncidentPdf: (id: string): Promise<Blob> =>
    api
      .get(`/api/reports/${id}/pdf`, { responseType: 'blob' })
      .then((r) => r.data as Blob),

  /**
   * GET /api/reports/analytics
   * Returns a Blob.
   */
  downloadAnalytics: (params?: Record<string, unknown>): Promise<Blob> =>
    api
      .get('/api/reports/analytics', { params, responseType: 'blob' })
      .then((r) => r.data as Blob),
};
