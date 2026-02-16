import { apiClient } from './client';
import type { AdminUserListResponse, RoleAssignmentResponse } from '@/types';

export const adminAPI = {
  listUsers: async (params: {
    page?: number;
    size?: number;
    email?: string;
    name?: string;
    role?: string;
    is_active?: boolean;
  } = {}): Promise<AdminUserListResponse> => {
    const query = new URLSearchParams();
    if (params.page) query.append('page', params.page.toString());
    if (params.size) query.append('size', params.size.toString());
    if (params.email) query.append('email', params.email);
    if (params.name) query.append('name', params.name);
    if (params.role) query.append('role', params.role);
    if (params.is_active !== undefined) query.append('is_active', params.is_active.toString());
    const qs = query.toString();
    return apiClient.get<AdminUserListResponse>(`/admin/users${qs ? `?${qs}` : ''}`);
  },

  assignRole: async (userId: string, roleName: string): Promise<RoleAssignmentResponse> => {
    return apiClient.post<RoleAssignmentResponse>(`/admin/users/${userId}/roles`, {
      role_name: roleName,
    });
  },

  removeRole: async (userId: string, roleId: string): Promise<void> => {
    return apiClient.delete<void>(`/admin/users/${userId}/roles/${roleId}`);
  },
};
