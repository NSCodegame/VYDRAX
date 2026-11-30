import api from './api';
import type {
  NotificationListResponse,
  AcknowledgeRequest,
  NotificationTestRequest,
  UnreadCountResponse,
} from '../types';

export const notificationsApi = {
  /** GET /api/notifications */
  list: (params?: Record<string, unknown>): Promise<NotificationListResponse> =>
    api.get('/api/notifications', { params }).then((r) => r.data),

  /** POST /api/notifications/{id}/acknowledge */
  acknowledge: (id: string, data?: AcknowledgeRequest): Promise<unknown> =>
    api.post(`/api/notifications/${id}/acknowledge`, data ?? {}).then((r) => r.data),

  /** POST /api/notifications/test */
  test: (data: NotificationTestRequest): Promise<unknown> =>
    api.post('/api/notifications/test', data).then((r) => r.data),

  /** GET /api/notifications/unread-count */
  getUnreadCount: (): Promise<UnreadCountResponse> =>
    api.get('/api/notifications/unread-count').then((r) => r.data),
};
