import api from './api';
import type { TokenResponse, UserMeResponse } from '../types';

export const authApi = {
  /** POST /api/auth/login */
  login: (email: string, password: string): Promise<TokenResponse> =>
    api.post('/api/auth/login', { email, password }).then((r) => r.data),

  /** POST /api/auth/logout */
  logout: (): Promise<void> =>
    api.post('/api/auth/logout').then((r) => r.data),

  /** GET /api/auth/me */
  me: (): Promise<UserMeResponse> =>
    api.get('/api/auth/me').then((r) => r.data),

  /** POST /api/auth/forgot-password */
  forgotPassword: (email: string): Promise<unknown> =>
    api.post('/api/auth/forgot-password', { email }).then((r) => r.data),

  /** POST /api/auth/reset-password */
  resetPassword: (token: string, newPassword: string): Promise<unknown> =>
    api.post('/api/auth/reset-password', { token, new_password: newPassword }).then((r) => r.data),
};
