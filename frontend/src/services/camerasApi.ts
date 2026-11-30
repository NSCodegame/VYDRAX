import api from './api';
import type {
  Camera,
  CameraCreate,
  CameraUpdate,
  CameraConnectRequest,
  CameraListResponse,
  Location,
  LocationCreate,
  LocationUpdate,
} from '../types';

export const camerasApi = {
  /** GET /api/cameras */
  list: (params?: Record<string, unknown>): Promise<CameraListResponse> =>
    api.get('/api/cameras', { params }).then((r) => r.data),

  /** GET /api/cameras/{id} */
  get: (id: string): Promise<Camera> =>
    api.get(`/api/cameras/${id}`).then((r) => r.data),

  /** POST /api/cameras */
  create: (data: CameraCreate): Promise<Camera> =>
    api.post('/api/cameras', data).then((r) => r.data),

  /** PUT /api/cameras/{id} */
  update: (id: string, data: CameraUpdate): Promise<Camera> =>
    api.put(`/api/cameras/${id}`, data).then((r) => r.data),

  /** DELETE /api/cameras/{id} */
  delete: (id: string): Promise<void> =>
    api.delete(`/api/cameras/${id}`).then((r) => r.data),

  /** POST /api/cameras/{id}/connect */
  connect: (id: string, data: CameraConnectRequest): Promise<unknown> =>
    api.post(`/api/cameras/${id}/connect`, data).then((r) => r.data),

  /** GET /api/cameras/{id}/status */
  getStatus: (id: string): Promise<unknown> =>
    api.get(`/api/cameras/${id}/status`).then((r) => r.data),
};

export const locationsApi = {
  list: (params?: Record<string, unknown>) =>
    api.get('/api/locations', { params }).then((r) => r.data),

  get: (id: string) =>
    api.get(`/api/locations/${id}`).then((r) => r.data),

  create: (data: LocationCreate) =>
    api.post('/api/locations', data).then((r) => r.data),

  update: (id: string, data: LocationUpdate) =>
    api.put(`/api/locations/${id}`, data).then((r) => r.data),

  delete: (id: string) =>
    api.delete(`/api/locations/${id}`),

  cameras: (id: string) =>
    api.get(`/api/locations/${id}/cameras`).then((r) => r.data),
};
