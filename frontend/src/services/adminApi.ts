import api from './api';
import type {
  UserCreate,
  UserUpdate,
  UserListResponse,
  SystemSetting,
  SystemSettingUpdate,
  AuditLog,
  SystemHealth,
} from '../types';

export const adminApi = {
  /** GET /api/admin/users */
  listUsers: (params?: Record<string, unknown>): Promise<UserListResponse> =>
    api.get('/api/admin/users', { params }).then((r) => r.data),

  /** POST /api/admin/users */
  createUser: (data: UserCreate): Promise<unknown> =>
    api.post('/api/admin/users', data).then((r) => r.data),

  /** PUT /api/admin/users/{id} */
  updateUser: (id: string, data: UserUpdate): Promise<unknown> =>
    api.put(`/api/admin/users/${id}`, data).then((r) => r.data),

  /** DELETE /api/admin/users/{id} */
  deleteUser: (id: string): Promise<void> =>
    api.delete(`/api/admin/users/${id}`).then((r) => r.data),

  /** GET /api/admin/settings */
  getSettings: (): Promise<SystemSetting[]> =>
    api.get('/api/admin/settings').then((r) => r.data?.settings ?? r.data),

  /** PUT /api/admin/settings */
  updateSettings: (data: SystemSettingUpdate | Record<string, unknown>): Promise<unknown> =>
    api.put('/api/admin/settings', data).then((r) => r.data),

  /** GET /api/admin/audit-logs */
  getAuditLogs: (params?: Record<string, unknown>): Promise<{ logs: AuditLog[]; total: number; page: number; page_size: number }> =>
    api.get('/api/admin/audit-logs', { params }).then((r) => r.data),

  /** GET /api/admin/model-registry */
  getModelRegistry: (): Promise<unknown> =>
    api.get('/api/admin/model-registry').then((r) => r.data),

  /** GET /api/admin/system-health */
  getSystemHealth: (): Promise<SystemHealth> =>
    api.get('/api/admin/system-health').then((r) => r.data),
};

