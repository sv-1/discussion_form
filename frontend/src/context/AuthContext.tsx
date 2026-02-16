import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { User } from '@/types';
import { authAPI, apiClient } from '@/api';

const USER_CACHE_KEY = 'cached_user';

function loadCachedUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_CACHE_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

function saveUserCache(user: User | null) {
  if (user) {
    localStorage.setItem(USER_CACHE_KEY, JSON.stringify(user));
  } else {
    localStorage.removeItem(USER_CACHE_KEY);
  }
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isAdmin: boolean;
  isModerator: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  /** Apply an already-fetched User object directly — avoids an extra GET /users/me */
  setUserData: (user: User) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  // Restore from cache immediately — no loading flash on page refresh
  const [user, setUserState] = useState<User | null>(() => {
    const token = localStorage.getItem('access_token');
    return token ? loadCachedUser() : null;
  });
  // isLoading is only true when we have a token but NO cached user yet
  const [isLoading, setIsLoading] = useState<boolean>(() => {
    const token = localStorage.getItem('access_token');
    return !!token && !loadCachedUser();
  });

  const setUser = useCallback((u: User | null) => {
    setUserState(u);
    saveUserCache(u);
  }, []);

  // Background refresh — validates token and gets fresh user data
  const fetchUser = useCallback(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }
    try {
      const userData = await authAPI.getMe();
      setUser(userData);
    } catch {
      apiClient.clearTokens();
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, [setUser]);

  useEffect(() => {
    // Always run a background refresh to validate token and get fresh data.
    // If cache existed isLoading is already false so the page renders immediately.
    fetchUser();
  }, [fetchUser]);

  const login = useCallback(async (email: string, password: string) => {
    const result = await authAPI.login({ username: email, password });
    apiClient.setTokens(result.access_token, result.refresh_token);
    setUser(result.user);
  }, [setUser]);

  const register = useCallback(async (email: string, password: string, name: string) => {
    const result = await authAPI.register({ email, password, name });
    apiClient.setTokens(result.access_token, result.refresh_token);
    setUser(result.user);
  }, [setUser]);

  const logout = useCallback(() => {
    apiClient.clearTokens();
    setUser(null);
  }, [setUser]);

  const refreshUser = useCallback(async () => {
    await fetchUser();
  }, [fetchUser]);

  const setUserData = useCallback((u: User) => {
    setUser(u);
  }, [setUser]);

  const isAdmin = !!user?.roles?.includes('admin');
  const isModerator = isAdmin || !!user?.roles?.includes('moderator');

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        isAdmin,
        isModerator,
        login,
        register,
        logout,
        refreshUser,
        setUserData,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
