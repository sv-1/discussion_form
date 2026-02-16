import { apiClient } from './client';
import type { SearchParams, SearchResponse } from '@/types';

export const searchAPI = {
  /**
   * Search threads and comments
   */
  search: async (params: SearchParams): Promise<SearchResponse> => {
    const queryParams = new URLSearchParams();
    
    if (params.q) queryParams.append('q', params.q);
    if (params.page) queryParams.append('page', params.page.toString());
    if (params.size) queryParams.append('size', params.size.toString());
    if (params.tags && params.tags.length > 0) {
      params.tags.forEach(tag => queryParams.append('tags', tag));
    }
    if (params.author) queryParams.append('author', params.author);

    return apiClient.get<SearchResponse>(`/search/threads?${queryParams.toString()}`);
  },
};
