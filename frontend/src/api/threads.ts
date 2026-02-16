import { apiClient } from './client';
import type {
  ThreadCreate,
  ThreadDetail,
  ThreadListParams,
  ThreadListResponse,
  ThreadUpdate,
  LikeResponse,
  ThreadLikeUsersResponse,
} from '@/types';

export const threadsAPI = {
  /**
   * Get list of threads with pagination and filtering
   */
  list: async (params: ThreadListParams = {}): Promise<ThreadListResponse> => {
    const queryParams = new URLSearchParams();
    
    if (params.page) queryParams.append('page', params.page.toString());
    if (params.size) queryParams.append('size', params.size.toString());
    if (params.sort_by) queryParams.append('sort_by', params.sort_by);
    if (params.tags && params.tags.length > 0) {
      params.tags.forEach(tag => queryParams.append('tags', tag));
    }

    return apiClient.get<ThreadListResponse>(`/threads?${queryParams.toString()}`);
  },

  /**
   * Get thread detail with nested comments
   */
  get: async (threadId: string): Promise<ThreadDetail> => {
    return apiClient.get<ThreadDetail>(`/threads/${threadId}`);
  },

  /**
   * Create a new thread
   */
  create: async (data: ThreadCreate): Promise<ThreadDetail> => {
    return apiClient.post<ThreadDetail>('/threads', data);
  },

  /**
   * Update a thread
   */
  update: async (threadId: string, data: ThreadUpdate): Promise<ThreadDetail> => {
    return apiClient.patch<ThreadDetail>(`/threads/${threadId}`, data);
  },

  /**
   * Delete a thread
   */
  delete: async (threadId: string): Promise<void> => {
    return apiClient.delete<void>(`/threads/${threadId}`);
  },

  /**
   * Like a thread
   */
  like: async (threadId: string): Promise<LikeResponse> => {
    return apiClient.post<LikeResponse>(`/threads/${threadId}/like`);
  },

  /**
   * Unlike a thread
   */
  unlike: async (threadId: string): Promise<LikeResponse> => {
    return apiClient.delete<LikeResponse>(`/threads/${threadId}/like`);
  },

  /**
   * Get paginated list of users who liked a thread
   */
  getLikes: async (
    threadId: string,
    params: { page?: number; size?: number } = {}
  ): Promise<ThreadLikeUsersResponse> => {
    const query = new URLSearchParams();
    if (params.page) query.append('page', params.page.toString());
    if (params.size) query.append('size', params.size.toString());
    const qs = query.toString();
    return apiClient.get<ThreadLikeUsersResponse>(
      `/threads/${threadId}/likes${qs ? `?${qs}` : ''}`
    );
  },
};
