import api from './api';
import type { Video, VideoUploadResponse, VideoStatusResponse, VideoListResponse } from '../types';

export const videosApi = {
  /** GET /api/videos — paginated list */
  list: (params?: Record<string, unknown>): Promise<VideoListResponse> =>
    api.get('/api/videos', { params }).then((r) => r.data),

  /** POST /api/videos/upload — multipart, with optional progress callback */
  upload: (
    file: File,
    cameraId?: string,
    onProgress?: (pct: number) => void,
  ): Promise<VideoUploadResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    return api
      .post('/api/videos/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        params: cameraId ? { camera_id: cameraId } : {},
        onUploadProgress: (evt) => {
          if (onProgress && evt.total) {
            onProgress(Math.round((evt.loaded / evt.total) * 100));
          }
        },
      })
      .then((r) => r.data);
  },

  /** GET /api/videos/{id} */
  get: (id: string): Promise<Video> =>
    api.get(`/api/videos/${id}`).then((r) => r.data),

  /** POST /api/videos/{id}/analyse */
  analyse: (id: string): Promise<unknown> =>
    api.post(`/api/videos/${id}/analyse`).then((r) => r.data),

  /** GET /api/videos/{id}/status */
  status: (id: string): Promise<VideoStatusResponse> =>
    api.get(`/api/videos/${id}/status`).then((r) => r.data),

  /** DELETE /api/videos/{id} */
  delete: (id: string): Promise<void> =>
    api.delete(`/api/videos/${id}`).then((r) => r.data),
};
