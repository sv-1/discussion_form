import { useEffect, useState, useCallback, useRef } from 'react';
import { useWebSocket } from '@/context';
import { notificationsAPI, type NotificationItem } from '@/api/notifications';
import { useAuth } from '@/context';
import toast from 'react-hot-toast';
import type { WSMessage } from '@/types';

export type { NotificationItem as Notification };

export function useNotifications() {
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

    // Toast
    const label =
      item.type === 'like_created' ? '👍 Someone liked your content!' :
      item.type === 'comment_created' ? '💬 New comment on your thread!' :
      item.type === 'reply_created' ? '↩️ Someone replied to your comment!' :
      item.type === 'mention' ? '📢 You were mentioned!' :
      item.content;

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
    // Optimistic update
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
    );
    setUnreadCount((c) => Math.max(0, c - 1));
    try {
      await notificationsAPI.markRead(id);
    } catch {
      // Rollback on failure
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: false } : n))
      );
      setUnreadCount((c) => c + 1);
    }
  }, [notifications]);

  // ── Mark all as read ──────────────────────────────────────────────────────
  const markAllRead = useCallback(async () => {
    if (unreadCount === 0) return;
    // Optimistic update
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
    try {
      await notificationsAPI.markAllRead();
    } catch {
      // Re-fetch on failure to get accurate state
      fetchNotifications();
    }
  }, [unreadCount, fetchNotifications]);

  return {
    notifications,
    unreadCount,
    isLoading,
    markRead,
    markAllRead,
    refetch: fetchNotifications,
  };
}
