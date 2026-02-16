import { apiClient } from './client';
import type {
  AuthResponse,
  LoginRequest,
  RegisterRequest,
  User,
} from '@/types';

export const authAPI = {
  /**
   * Register a new user — returns tokens + user data in one call (no separate login needed)
   */
  register: async (data: RegisterRequest): Promise<AuthResponse> => {
    return apiClient.post<AuthResponse>('/auth/register', data);
  },

  /**
   * Login user — returns tokens + user data in one call (no separate /users/me needed)
   */
  login: async (data: LoginRequest): Promise<AuthResponse> => {
    // OAuth2 password flow requires form-urlencoded
    const formData = new URLSearchParams();
    formData.append('username', data.username);
    formData.append('password', data.password);

    return apiClient.post<AuthResponse>('/auth/login', formData, {
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
    });
  },

  /**
   * Refresh access token
   */
  refresh: async (refreshToken: string): Promise<AuthResponse> => {
    return apiClient.post<AuthResponse>('/auth/refresh', {
      refresh_token: refreshToken,
    });
  },

  /**
   * Get current user profile
   */
  getMe: async (): Promise<User> => {
    return apiClient.get<User>('/users/me');
  },

  /**
   * Update current user profile
   */
  updateMe: async (data: { name?: string; bio?: string; avatar_url?: string }): Promise<User> => {
    return apiClient.put<User>('/users/me', data);
  },

  /**
   * Request a password reset token (sent to user's email)
   */
  requestPasswordReset: async (email: string): Promise<void> => {
    await apiClient.post('/auth/reset-password-request', { email });
  },

  /**
   * Confirm password reset using the reset token
   */
  resetPassword: async (resetToken: string, newPassword: string): Promise<void> => {
    await apiClient.post('/auth/reset-password', {
      reset_token: resetToken,
      new_password: newPassword,
    });
  },

  /**
   * Change password while authenticated (requires current password)
   */
  changePassword: async (currentPassword: string, newPassword: string): Promise<void> => {
    await apiClient.put('/users/me/password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
  },
};
