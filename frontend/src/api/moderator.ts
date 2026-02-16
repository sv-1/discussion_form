import { apiClient } from './client';
import type { ModeratorQueueResponse, ModeratorStats } from '@/types';

export const moderatorAPI = {
  getQueue: async (params: {
    status?: 'pending' | 'completed';
    page?: number;
    size?: number;
  } = {}): Promise<ModeratorQueueResponse> => {
    const query = new URLSearchParams();
    if (params.status) query.append('status', params.status);
    if (params.page) query.append('page', params.page.toString());
    if (params.size) query.append('size', params.size.toString());
    const qs = query.toString();
    return apiClient.get<ModeratorQueueResponse>(`/moderator/queue${qs ? `?${qs}` : ''}`);
  },

  reviewItem: async (itemId: string, action: 'approved' | 'deleted'): Promise<void> => {
    return apiClient.post<void>(`/moderator/queue/${itemId}/review`, { action });
  },

  getStats: async (): Promise<ModeratorStats> => {
    return apiClient.get<ModeratorStats>('/moderator/stats');
  },
};
