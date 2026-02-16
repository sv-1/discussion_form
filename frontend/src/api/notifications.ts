import { APIClient, DEFAULT_API_BASE_URL } from './client';

const NOTIFICATIONS_API_BASE_URL =
  import.meta.env.VITE_NOTIFICATIONS_API_BASE_URL ||
  'http://localhost:8001';

const notificationsClient = new APIClient(
  NOTIFICATIONS_API_BASE_URL,
  DEFAULT_API_BASE_URL
);

export interface NotificationItem {
  id: string;
  type: string;
  content: string;
  link?: string;
  is_read: boolean;
  created_at: string;
}

export interface NotificationsListResponse {
  items: NotificationItem[];
  unread_count: number;
}

export const notificationsAPI = {
  getAll: async (): Promise<NotificationsListResponse> =>
    notificationsClient.get<NotificationsListResponse>('/users/me/notifications'),

  markRead: async (id: string): Promise<NotificationItem> =>
    notificationsClient.put<NotificationItem>(`/users/me/notifications/${id}/read`),

  markAllRead: async (): Promise<void> =>
    notificationsClient.put('/users/me/notifications/read-all'),
};
