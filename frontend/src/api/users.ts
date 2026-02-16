import { apiClient } from './client';
import type { MentionUser, PublicUserProfile, UserThreadsResponse } from '@/types';

export const usersAPI = {
  getPublicProfile: async (userId: string): Promise<PublicUserProfile> => {
    return apiClient.get<PublicUserProfile>(`/users/${userId}`);
  },

  getUserThreads: async (
    userId: string,
    params: { page?: number; size?: number } = {}
  ): Promise<UserThreadsResponse> => {
    const query = new URLSearchParams();
    if (params.page) query.append('page', params.page.toString());
    if (params.size) query.append('size', params.size.toString());
    const qs = query.toString();
    return apiClient.get<UserThreadsResponse>(`/users/${userId}/threads${qs ? `?${qs}` : ''}`);
  },

  searchUsers: async (query: string): Promise<MentionUser[]> => {
    return apiClient.get<MentionUser[]>(`/users/search?q=${encodeURIComponent(query)}`);
  },
};
