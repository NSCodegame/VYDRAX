import React, {
  createContext,
  useContext,
  useEffect,
  useRef,
  useCallback,
  useState,
} from 'react';
import { useAuth } from './AuthContext';

// ── Types ─────────────────────────────────────────────────────────────────────

type EventHandler = (data: unknown) => void;

export interface WebSocketContextValue {
  isConnected: boolean;
  /** Subscribe to an event type. Returns an unsubscribe function. */
  subscribe(eventType: string, handler: EventHandler): () => void;
  unsubscribe(eventType: string, handler: EventHandler): void;
  sendMessage(data: unknown): void;
}

// ── Context ───────────────────────────────────────────────────────────────────

const WebSocketContext = createContext<WebSocketContextValue | undefined>(undefined);

// ── Constants ─────────────────────────────────────────────────────────────────

const TOKEN_KEY = 'vydrax_token';
const MAX_RETRIES = 5;
const BASE_BACKOFF_MS = 1_000;

// ── Provider ──────────────────────────────────────────────────────────────────

export function WebSocketProvider({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuth();
  const [isConnected, setIsConnected] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const handlersRef = useRef<Map<string, Set<EventHandler>>>(new Map());
  const retryCountRef = useRef(0);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  // Track whether we intentionally closed the socket (logout / unmount)
  const intentionalCloseRef = useRef(false);

  // ── Core connect function ───────────────────────────────────────────────────

  const connect = useCallback(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) return;

    const baseUrl = import.meta.env.VITE_WS_URL ?? 'ws://localhost:8000';
    const wsUrl = `${baseUrl}/ws?token=${token}`;

    intentionalCloseRef.current = false;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      retryCountRef.current = 0;
    };

    ws.onclose = () => {
      setIsConnected(false);
      wsRef.current = null;

      if (intentionalCloseRef.current) return;

      // Exponential backoff reconnect, up to MAX_RETRIES
      if (retryCountRef.current < MAX_RETRIES) {
        const delay = BASE_BACKOFF_MS * Math.pow(2, retryCountRef.current);
        retryCountRef.current += 1;
        retryTimerRef.current = setTimeout(() => {
          if (!intentionalCloseRef.current && localStorage.getItem(TOKEN_KEY)) {
            connect();
          }
        }, delay);
      }
    };

    ws.onerror = () => {
      // onclose fires after onerror; let onclose handle reconnect
    };

    ws.onmessage = (event: MessageEvent) => {
      try {
        const msg = JSON.parse(event.data as string) as { type: string; data: unknown };
        const handlers = handlersRef.current.get(msg.type);
        handlers?.forEach((h) => h(msg.data));

        // Wildcard subscribers receive the full envelope
        const wildcardHandlers = handlersRef.current.get('*');
        wildcardHandlers?.forEach((h) => h(msg));
      } catch {
        // Silently drop malformed messages
      }
    };
  }, []);

  // ── Disconnect helper ───────────────────────────────────────────────────────

  const disconnect = useCallback(() => {
    intentionalCloseRef.current = true;
    if (retryTimerRef.current !== null) {
      clearTimeout(retryTimerRef.current);
      retryTimerRef.current = null;
    }
    retryCountRef.current = 0;
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setIsConnected(false);
  }, []);

  // ── Connect / disconnect based on auth state ───────────────────────────────

  useEffect(() => {
    if (isAuthenticated) {
      connect();
    } else {
      disconnect();
    }

    return () => {
      disconnect();
    };
    // connect and disconnect are stable (useCallback with no deps)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  // ── subscribe ───────────────────────────────────────────────────────────────

  const subscribe = useCallback(
    (eventType: string, handler: EventHandler): (() => void) => {
      if (!handlersRef.current.has(eventType)) {
        handlersRef.current.set(eventType, new Set());
      }
      handlersRef.current.get(eventType)!.add(handler);

      return () => {
        handlersRef.current.get(eventType)?.delete(handler);
      };
    },
    [],
  );

  // ── unsubscribe ─────────────────────────────────────────────────────────────

  const unsubscribe = useCallback((eventType: string, handler: EventHandler): void => {
    handlersRef.current.get(eventType)?.delete(handler);
  }, []);

  // ── sendMessage ─────────────────────────────────────────────────────────────

  const sendMessage = useCallback((data: unknown): void => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data));
    }
  }, []);

  // ── Context value ───────────────────────────────────────────────────────────

  const value: WebSocketContextValue = {
    isConnected,
    subscribe,
    unsubscribe,
    sendMessage,
  };

  return (
    <WebSocketContext.Provider value={value}>
      {children}
    </WebSocketContext.Provider>
  );
}

// ── Hook ──────────────────────────────────────────────────────────────────────

export function useWebSocket(): WebSocketContextValue {
  const ctx = useContext(WebSocketContext);
  if (!ctx) {
    throw new Error('useWebSocket must be used within a WebSocketProvider');
  }
  return ctx;
}
