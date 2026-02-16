import { apiClient } from './client';
import type {
  Comment,
  CommentCreate,
  CommentUpdate,
  LikeResponse,
} from '@/types';

export const commentsAPI = {
  /**
   * Create a comment on a thread
   */
  create: async (threadId: string, data: CommentCreate): Promise<Comment> => {
    return apiClient.post<Comment>(`/threads/${threadId}/comments`, data);
  },

  /**
   * Update a comment
   */
  update: async (commentId: string, data: CommentUpdate): Promise<Comment> => {
    return apiClient.patch<Comment>(`/comments/${commentId}`, data);
  },

  /**
   * Delete a comment
   */
  delete: async (commentId: string): Promise<void> => {
    return apiClient.delete<void>(`/comments/${commentId}`);
  },

  /**
   * Like a comment
   */
  like: async (commentId: string): Promise<LikeResponse> => {
    return apiClient.post<LikeResponse>(`/comments/${commentId}/like`);
  },

  /**
   * Unlike a comment
   */
  unlike: async (commentId: string): Promise<LikeResponse> => {
    return apiClient.delete<LikeResponse>(`/comments/${commentId}/like`);
  },
};
