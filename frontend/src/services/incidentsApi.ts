import api from './api';
import type {
  Incident,
  IncidentCreate,
  IncidentUpdate,
  IncidentDetail,
  IncidentNote,
  IncidentNoteCreate,
  IncidentVerifyRequest,
  IncidentAssignRequest,
  IncidentEscalateRequest,
  IncidentResolveRequest,
  IncidentListResponse,
} from '../types';

export const incidentsApi = {
  /** GET /api/incidents */
  list: (params?: Record<string, unknown>): Promise<IncidentListResponse> =>
    api.get('/api/incidents', { params }).then((r) => ({ ...r.data, items: r.data.incidents ?? r.data.items ?? [] })),

  /** GET /api/incidents/{id} */
  get: (id: string): Promise<IncidentDetail> =>
    api.get(`/api/incidents/${id}`).then((r) => r.data),

  /** POST /api/incidents */
  create: (data: IncidentCreate): Promise<Incident> =>
    api.post('/api/incidents', data).then((r) => r.data),

  /** PUT /api/incidents/{id} */
  update: (id: string, data: IncidentUpdate): Promise<Incident> =>
    api.put(`/api/incidents/${id}`, data).then((r) => r.data),

  /** POST /api/incidents/{id}/verify */
  verify: (id: string, data: IncidentVerifyRequest): Promise<unknown> =>
    api.post(`/api/incidents/${id}/verify`, data).then((r) => r.data),

  /** POST /api/incidents/{id}/assign */
  assign: (id: string, data: IncidentAssignRequest): Promise<unknown> =>
    api.post(`/api/incidents/${id}/assign`, data).then((r) => r.data),

  /** POST /api/incidents/{id}/escalate */
  escalate: (id: string, data: IncidentEscalateRequest): Promise<unknown> =>
    api.post(`/api/incidents/${id}/escalate`, data).then((r) => r.data),

  /** POST /api/incidents/{id}/resolve */
  resolve: (id: string, data: IncidentResolveRequest): Promise<unknown> =>
    api.post(`/api/incidents/${id}/resolve`, data).then((r) => r.data),

  /** POST /api/incidents/{id}/notes */
  addNote: (id: string, data: IncidentNoteCreate): Promise<IncidentNote> =>
    api.post(`/api/incidents/${id}/notes`, data).then((r) => r.data),
};

