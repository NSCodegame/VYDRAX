import api from './api';
import type {
  EmergencyContact,
  EmergencyContactCreate,
  EmergencyContactUpdate,
  EmergencyContactListResponse,
  EmergencyActionRequest,
  EmergencyActionResponse,
} from '../types';

export const emergencyApi = {
  /** GET /api/emergency/contacts */
  listContacts: (params?: Record<string, unknown>): Promise<EmergencyContactListResponse> =>
    api.get('/api/emergency/contacts', { params }).then((r) => r.data),

  /** GET /api/emergency/contacts/{id} */
  getContact: (id: string): Promise<EmergencyContact> =>
    api.get(`/api/emergency/contacts/${id}`).then((r) => r.data),

  /** POST /api/emergency/contacts */
  createContact: (data: EmergencyContactCreate): Promise<EmergencyContact> =>
    api.post('/api/emergency/contacts', data).then((r) => r.data),

  /** PUT /api/emergency/contacts/{id} */
  updateContact: (id: string, data: EmergencyContactUpdate): Promise<EmergencyContact> =>
    api.put(`/api/emergency/contacts/${id}`, data).then((r) => r.data),

  /** DELETE /api/emergency/contacts/{id} */
  deleteContact: (id: string): Promise<void> =>
    api.delete(`/api/emergency/contacts/${id}`).then((r) => r.data),

  /** POST /api/emergency/actions */
  recordAction: (data: EmergencyActionRequest): Promise<EmergencyActionResponse> =>
    api.post('/api/emergency/actions', data).then((r) => r.data),

  /** GET /api/emergency/actions/{incident_id} */
  getActions: (incidentId: string): Promise<EmergencyActionResponse[]> =>
    api.get(`/api/emergency/actions/${incidentId}`).then((r) => r.data),
};
