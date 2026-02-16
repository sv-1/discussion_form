import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from 'react';
import type { WSMessage } from '@/types';

const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000';

type MessageHandler = (message: WSMessage) => void;
type ConnectionState = 'connecting' | 'connected' | 'disconnected' | 'error';

interface WebSocketContextType {
  connect: (threadId: string, token: string) => void;
  disconnect: () => void;
  sendMessage: (message: WSMessage) => void;
  addMessageHandler: (handler: MessageHandler) => () => void;
  addGlobalMessageHandler: (handler: MessageHandler) => () => void;
  connectionState: ConnectionState;
  isConnected: boolean;
  connectGlobal: (token: string) => void;
  disconnectGlobal: () => void;
}

const WebSocketContext = createContext<WebSocketContextType | undefined>(undefined);

export function WebSocketProvider({ children }: { children: React.ReactNode }) {
  const wsRef = useRef<WebSocket | null>(null);
  const globalWsRef = useRef<WebSocket | null>(null);
  const handlersRef = useRef<Set<MessageHandler>>(new Set());
  const globalHandlersRef = useRef<Set<MessageHandler>>(new Set());
  const reconnectTimeoutRef = useRef<number | null>(null);
  const globalReconnectTimeoutRef = useRef<number | null>(null);
  const heartbeatIntervalRef = useRef<number | null>(null);
  const globalHeartbeatIntervalRef = useRef<number | null>(null);
  const [connectionState, setConnectionState] = useState<ConnectionState>('disconnected');
  const [currentThreadId, setCurrentThreadId] = useState<string | null>(null);
  const [currentToken, setCurrentToken] = useState<string | null>(null);
  const globalTokenRef = useRef<string | null>(null);

  const cleanup = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    if (heartbeatIntervalRef.current) {
      clearInterval(heartbeatIntervalRef.current);
      heartbeatIntervalRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  const startHeartbeat = useCallback(() => {
    // Send ping every 15 seconds
    heartbeatIntervalRef.current = window.setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'ping' }));
      }
    }, 15000) as unknown as number;
  }, []);

  const connect = useCallback((threadId: string, token: string) => {
    cleanup();

    setCurrentThreadId(threadId);
    setCurrentToken(token);
    setConnectionState('connecting');

    const url = `${WS_BASE_URL}/api/v1/ws/threads/${threadId}?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(url);

    ws.onopen = () => {
      console.log('[WebSocket] Connected');
      setConnectionState('connected');
      startHeartbeat();
    };

    ws.onmessage = (event: MessageEvent) => {
      try {
        const message: WSMessage = JSON.parse(event.data);
        
        // Auto-respond to ping
        if (message.type === 'ping') {
          ws.send(JSON.stringify({ type: 'pong' }));
          return;
        }

        // Notify all handlers
        handlersRef.current.forEach((handler) => {
          try {
            handler(message);
          } catch (error) {
            console.error('[WebSocket] Handler error:', error);
          }
        });
      } catch (error) {
        console.error('[WebSocket] Failed to parse message:', error);
      }
    };

    ws.onerror = (error) => {
      console.error('[WebSocket] Error:', error);
      setConnectionState('error');
    };

    ws.onclose = (event) => {
      console.log('[WebSocket] Closed:', event.code, event.reason);
      setConnectionState('disconnected');
      cleanup();

      // Auto-reconnect after 3 seconds if it wasn't a clean close
      if (event.code !== 1000 && currentThreadId && currentToken) {
        reconnectTimeoutRef.current = window.setTimeout(() => {
          console.log('[WebSocket] Attempting reconnect...');
          connect(currentThreadId, currentToken);
        }, 3000) as unknown as number;
      }
    };

    wsRef.current = ws;
  }, [cleanup, startHeartbeat, currentThreadId, currentToken]);

  const disconnect = useCallback(() => {
    setCurrentThreadId(null);
    setCurrentToken(null);
    cleanup();
    setConnectionState('disconnected');
  }, [cleanup]);

  const sendMessage = useCallback((message: WSMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    } else {
      console.warn('[WebSocket] Cannot send message, not connected');
    }
  }, []);

  const addMessageHandler = useCallback((handler: MessageHandler) => {
    handlersRef.current.add(handler);
    return () => {
      handlersRef.current.delete(handler);
    };
  }, []);
  
  const addGlobalMessageHandler = useCallback((handler: MessageHandler) => {
    globalHandlersRef.current.add(handler);
    return () => {
      globalHandlersRef.current.delete(handler);
    };
  }, []);

  const startGlobalHeartbeat = useCallback(() => {
    globalHeartbeatIntervalRef.current = window.setInterval(() => {
      if (globalWsRef.current?.readyState === WebSocket.OPEN) {
        globalWsRef.current.send(JSON.stringify({ type: 'ping' }));
      }
    }, 15000) as unknown as number;
  }, []);

  const connectGlobal = useCallback((token: string) => {
    // Clean up existing global connection
    if (globalReconnectTimeoutRef.current) {
      clearTimeout(globalReconnectTimeoutRef.current);
      globalReconnectTimeoutRef.current = null;
    }
    if (globalHeartbeatIntervalRef.current) {
      clearInterval(globalHeartbeatIntervalRef.current);
      globalHeartbeatIntervalRef.current = null;
    }
    if (globalWsRef.current) {
      globalWsRef.current.close();
      globalWsRef.current = null;
    }

    globalTokenRef.current = token;
    const url = `${WS_BASE_URL}/api/v1/ws/user?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(url);

    ws.onopen = () => {
      console.log('[Global WebSocket] Connected');
      startGlobalHeartbeat();
    };

    ws.onmessage = (event: MessageEvent) => {
      try {
        const message: WSMessage = JSON.parse(event.data);
        
        if (message.type === 'ping') {
          ws.send(JSON.stringify({ type: 'pong' }));
          return;
        }

        // Notify global handlers only
        globalHandlersRef.current.forEach((handler) => {
          try {
            handler(message);
          } catch (error) {
            console.error('[Global WebSocket] Handler error:', error);
          }
        });
      } catch (error) {
        console.error('[Global WebSocket] Failed to parse message:', error);
      }
    };

    ws.onerror = (error) => {
      console.error('[Global WebSocket] Error:', error);
    };

    ws.onclose = (event) => {
      console.log('[Global WebSocket] Closed:', event.code, event.reason);
      
      // Auto-reconnect after 3 seconds if it wasn't a clean close
      if (event.code !== 1000 && globalTokenRef.current) {
        globalReconnectTimeoutRef.current = window.setTimeout(() => {
          console.log('[Global WebSocket] Attempting reconnect...');
          connectGlobal(globalTokenRef.current!);
        }, 3000) as unknown as number;
      }
    };

    globalWsRef.current = ws;
  }, [startGlobalHeartbeat]);

  const disconnectGlobal = useCallback(() => {
    globalTokenRef.current = null;
    if (globalReconnectTimeoutRef.current) {
      clearTimeout(globalReconnectTimeoutRef.current);
      globalReconnectTimeoutRef.current = null;
    }
    if (globalHeartbeatIntervalRef.current) {
      clearInterval(globalHeartbeatIntervalRef.current);
      globalHeartbeatIntervalRef.current = null;
    }
    if (globalWsRef.current) {
      globalWsRef.current.close();
      globalWsRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      cleanup();
      disconnectGlobal();
    };
  }, [cleanup, disconnectGlobal]);

  return (
    <WebSocketContext.Provider
      value={{
        connect,
        disconnect,
        sendMessage,
        addMessageHandler,
        addGlobalMessageHandler,
        connectionState,
        isConnected: connectionState === 'connected',
        connectGlobal,
        disconnectGlobal,
      }}
    >
      {children}
    </WebSocketContext.Provider>
  );
}

export function useWebSocket() {
  const context = useContext(WebSocketContext);
  if (context === undefined) {
    throw new Error('useWebSocket must be used within a WebSocketProvider');
  }
  return context;
}
