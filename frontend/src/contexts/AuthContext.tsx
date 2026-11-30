import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import type { UserMeResponse, TokenResponse } from '../types/index';

const TOKEN_KEY = 'vydrax_token';

// ── Context value type ────────────────────────────────────────────────────────

export interface AuthContextValue {
  user: UserMeResponse | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login(email: string, password: string): Promise<void>;
  logout(): Promise<void>;
  refreshUser(): Promise<void>;
}

// ── Context ───────────────────────────────────────────────────────────────────

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

// ── Provider ──────────────────────────────────────────────────────────────────

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserMeResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Restore session from localStorage on mount
  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) {
      setIsLoading(false);
      return;
    }
    api
      .get<UserMeResponse>('/api/auth/me')
      .then((res) => setUser(res.data))
      .catch(() => {
        localStorage.removeItem(TOKEN_KEY);
        setUser(null);
      })
      .finally(() => setIsLoading(false));
  }, []);

  // ── login ─────────────────────────────────────────────────────────────────

  const login = useCallback(async (email: string, password: string): Promise<void> => {
    const { data } = await api.post<TokenResponse>('/api/auth/login', { email, password });
    localStorage.setItem(TOKEN_KEY, data.access_token);

    const meRes = await api.get<UserMeResponse>('/api/auth/me');
    setUser(meRes.data);
  }, []);

  // ── logout ────────────────────────────────────────────────────────────────

  const logout = useCallback(async (): Promise<void> => {
    try {
      await api.post('/api/auth/logout');
    } catch {
      // best-effort: proceed regardless of server response
    }
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
  }, []);

  // ── refreshUser ───────────────────────────────────────────────────────────

  const refreshUser = useCallback(async (): Promise<void> => {
    const { data } = await api.get<UserMeResponse>('/api/auth/me');
    setUser(data);
  }, []);

  // ── Context value ─────────────────────────────────────────────────────────

  const value: AuthContextValue = {
    user,
    isAuthenticated: !!user,
    isLoading,
    login,
    logout,
    refreshUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// ── Hook ──────────────────────────────────────────────────────────────────────

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
