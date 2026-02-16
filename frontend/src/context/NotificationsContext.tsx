import React, { createContext, useContext, useEffect, useState, useCallback, useRef } from 'react';
import { useWebSocket } from '@/context';
import { notificationsAPI, type NotificationItem } from '@/api/notifications';
import { useAuth } from '@/context';
import toast from 'react-hot-toast';
import type { WSMessage } from '@/types';

interface NotificationsState {
  notifications: NotificationItem[];
  unreadCount: number;
  isLoading: boolean;
  markRead: (id: string) => Promise<void>;
  markAllRead: () => Promise<void>;
  refetch: () => Promise<void>;
}

const NotificationsContext = createContext<NotificationsState | null>(null);

export const NotificationsProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const { addGlobalMessageHandler } = useWebSocket();

  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const fetchedRef = useRef(false);

  // ── Fetch existing notifications from server on mount ────────────────────
  const fetchNotifications = useCallback(async () => {
    if (!isAuthenticated) return;
    setIsLoading(true);
    try {
      const res = await notificationsAPI.getAll();
      setNotifications(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      // silently ignore — notifications are non-critical
    } finally {
      setIsLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (isAuthenticated && !fetchedRef.current) {
      fetchedRef.current = true;
      fetchNotifications();
    }
    if (!isAuthenticated) {
      fetchedRef.current = false;
      setNotifications([]);
      setUnreadCount(0);
    }
  }, [isAuthenticated, fetchNotifications]);

  // ── Real-time: prepend new notifications that arrive via WebSocket ────────
  const handleWSMessage = useCallback((message: WSMessage) => {
    if (message.type !== 'notification' || !message.payload) return;

    const item: NotificationItem = {
      id: message.payload.id,
      type: message.payload.type,
      content: message.payload.content,
      link: message.payload.link,
      is_read: false,
      created_at: message.payload.created_at,
    };

    setNotifications((prev) => [item, ...prev]);
    setUnreadCount((c) => c + 1);

    // Toast — prefix with an icon then show the actual message (which includes the actor name)
    const icon =
      item.type === 'like_created' ? '❤️' :
      item.type === 'comment_created' ? '💬' :
      item.type === 'reply_created' ? '↩️' :
      item.type === 'mention' ? '📢' : '🔔';
    const label = `${icon} ${item.content}`;

    toast.success(label, { duration: 4000 });
  }, []);

  useEffect(() => {
    const unsubscribe = addGlobalMessageHandler(handleWSMessage);
    return unsubscribe;
  }, [addGlobalMessageHandler, handleWSMessage]);

  // ── Mark one as read ──────────────────────────────────────────────────────
  const markRead = useCallback(async (id: string) => {
    const target = notifications.find((n) => n.id === id);
    if (!target || target.is_read) return;
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
    );
    setUnreadCount((c) => Math.max(0, c - 1));
    try {
      await notificationsAPI.markRead(id);
    } catch {
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: false } : n))
      );
      setUnreadCount((c) => c + 1);
    }
  }, [notifications]);

  // ── Mark all as read ──────────────────────────────────────────────────────
  const markAllRead = useCallback(async () => {
    if (unreadCount === 0) return;
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
    try {
      await notificationsAPI.markAllRead();
    } catch {
      fetchNotifications();
    }
  }, [unreadCount, fetchNotifications]);

  return (
    <NotificationsContext.Provider
      value={{ notifications, unreadCount, isLoading, markRead, markAllRead, refetch: fetchNotifications }}
    >
      {children}
    </NotificationsContext.Provider>
  );
};

export function useNotificationsContext(): NotificationsState {
  const ctx = useContext(NotificationsContext);
  if (!ctx) throw new Error('useNotificationsContext must be used inside NotificationsProvider');
  return ctx;
}
