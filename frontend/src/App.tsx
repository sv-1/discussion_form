import React, { useEffect, useRef, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useNavigate, Link } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';
import { AuthProvider, WebSocketProvider, useAuth, useWebSocket } from './context';
import { NotificationsProvider } from './context/NotificationsContext';
import { LoadingPage } from './components/common';
import NotificationBell from './components/NotificationBell';

// Pages
import HomePage from './pages/HomePage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import ThreadDetailPage from './pages/ThreadDetailPage';
import CreateThreadPage from './pages/CreateThreadPage';
import UserProfilePage from './pages/UserProfilePage';
import AdminPage from './pages/AdminPage';
import ModeratorPage from './pages/ModeratorPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage';
import ResetPasswordPage from './pages/ResetPasswordPage';
import SearchPage from './pages/SearchPage';

type ThemeMode = 'light' | 'dark';

const THEME_STORAGE_KEY = 'discussion_forum_theme';

const resolveInitialTheme = (): ThemeMode => {
  if (typeof window === 'undefined') {
    return 'light';
  }

  const savedTheme = window.localStorage.getItem(THEME_STORAGE_KEY);
  if (savedTheme === 'light' || savedTheme === 'dark') {
    return savedTheme;
  }

  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  return prefersDark ? 'dark' : 'light';
};

// Create React Query client
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 5000,
    },
  },
});

// Protected route wrapper
const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, isLoading, user } = useAuth();

  // Only block rendering when we are still fetching AND have no user at all.
  // If the user is already in state (from cache) we can proceed immediately.
  if (isLoading && !user) {
    return <LoadingPage />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
};

// Navigation bar
const Navbar: React.FC<{ theme: ThemeMode; onToggleTheme: () => void }> = ({
  theme,
  onToggleTheme,
}) => {
  const { user, isAuthenticated, isAdmin, isModerator, logout } = useAuth();
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const parseSearchInput = (raw: string): { q: string; author?: string; tags: string[] } => {
    const tokens = raw
      .trim()
      .split(/\s+/)
      .map((token) => token.trim())
      .filter(Boolean);

    const tags: string[] = [];
    let author: string | undefined;
    const queryParts: string[] = [];

    for (const token of tokens) {
      if (token.startsWith('#') && token.length > 1) {
        const normalized = token
          .slice(1)
          .toLowerCase()
          .replace(/[^a-z0-9\-]/g, '')
          .replace(/-+/g, '-')
          .replace(/^-+|-+$/g, '')
          .slice(0, 64);
        if (normalized && !tags.includes(normalized)) {
          tags.push(normalized);
        }
        continue;
      }
      if (token.startsWith('@') && token.length > 1) {
        const normalizedAuthor = token.slice(1).replace(/[^\w.\-]/g, '');
        if (normalizedAuthor) {
          author = normalizedAuthor;
        }
        continue;
      }
      queryParts.push(token);
    }

    const q = queryParts.join(' ').trim();
    return { q, author, tags };
  };

  const navigateToSearch = (rawInput: string, replace = false) => {
    const parsed = parseSearchInput(rawInput);
    if (!parsed.q && !parsed.author && parsed.tags.length === 0) {
      navigate('/search', { replace });
      return;
    }

    const params = new URLSearchParams();
    if (parsed.q) {
      params.set('q', parsed.q);
    }
    if (parsed.author) {
      params.set('author', parsed.author);
    }
    for (const tag of parsed.tags) {
      params.append('tags', tag);
    }
    navigate(`/search?${params.toString()}`, { replace });
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value;
    setSearchQuery(val);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => navigateToSearch(val, true), 300);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (debounceRef.current) clearTimeout(debounceRef.current);
    navigateToSearch(searchQuery);
  };

  return (
    <nav className="bg-white shadow-sm border-b">
      <div className="max-w-7xl mx-auto px-4">
        <div className="flex items-center justify-between h-16 gap-4">
          <div className="flex items-center gap-3 shrink-0">
            <button
              type="button"
              onClick={onToggleTheme}
              className="p-2 rounded-lg border border-gray-300 bg-white text-gray-700 hover:bg-gray-100 transition-colors"
              aria-label={
                theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'
              }
              title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            >
              {theme === 'dark' ? (
                <svg
                  className="w-4 h-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M12 3v2m0 14v2m9-9h-2M5 12H3m15.36 6.36l-1.41-1.41M7.05 7.05 5.64 5.64m12.72 0-1.41 1.41M7.05 16.95l-1.41 1.41M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8z"
                  />
                </svg>
              ) : (
                <svg
                  className="w-4 h-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M21 12.79A9 9 0 1 1 11.21 3a7 7 0 0 0 9.79 9.79z"
                  />
                </svg>
              )}
            </button>
            <Link to="/" className="text-xl font-bold text-primary-600">
              Discussion Forum
            </Link>
          </div>

          {/* Global search bar */}
          <form onSubmit={handleSearchSubmit} className="flex-1 max-w-md">
            <div className="relative">
              <svg
                className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z"
                />
              </svg>
              <input
                type="search"
                value={searchQuery}
                onChange={handleSearchChange}
                placeholder="Search threads, tags, authors..."
                className="w-full pl-9 pr-3 py-2 text-sm border rounded-lg bg-gray-50 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:bg-white transition-colors"
              />
            </div>
          </form>

          <div className="flex items-center gap-4 shrink-0">
            {isAuthenticated ? (
              <>
                {isModerator && (
                  <Link
                    to="/moderator"
                    className="text-yellow-600 hover:text-yellow-700 font-medium transition-colors"
                  >
                    Moderator Panel
                  </Link>
                )}
                {isAdmin && (
                  <Link
                    to="/admin"
                    className="text-red-600 hover:text-red-700 font-medium transition-colors"
                  >
                    Admin Panel
                  </Link>
                )}
                <NotificationBell />
                <Link
                  to={`/profile/${user?.id}`}
                  className="flex items-center gap-2 text-gray-700 hover:text-primary-600 transition-colors"
                >
                  <span className="w-7 h-7 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center text-xs font-semibold overflow-hidden">
                    {user?.avatar_url ? (
                      <img src={user.avatar_url} alt="" className="w-full h-full object-cover rounded-full" />
                    ) : (
                      (user?.name || user?.email || '?')[0].toUpperCase()
                    )}
                  </span>
                  <span className="text-sm font-medium">{user?.name || user?.email}</span>
                </Link>
                <button
                  onClick={logout}
                  className="text-gray-600 hover:text-gray-900 transition-colors text-sm"
                >
                  Logout
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="text-gray-600 hover:text-gray-900 transition-colors">
                  Login
                </Link>
                <Link
                  to="/register"
                  className="bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700 transition-colors"
                >
                  Register
                </Link>
              </>
            )}
          </div>
        </div>
      </div>
    </nav>
  );
};

// Notification listener component - must be inside WebSocketProvider
const NotificationListener: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { connectGlobal, disconnectGlobal } = useWebSocket();
  const { isAuthenticated } = useAuth();
  const hasConnectedRef = React.useRef(false);

  useEffect(() => {
    if (isAuthenticated) {
      const token = localStorage.getItem('access_token');
      if (token && !hasConnectedRef.current) {
        connectGlobal(token);
        hasConnectedRef.current = true;
      }
    } else {
      if (hasConnectedRef.current) {
        disconnectGlobal();
        hasConnectedRef.current = false;
      }
    }
    
    return () => {
      if (hasConnectedRef.current) {
        disconnectGlobal();
        hasConnectedRef.current = false;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  return <>{children}</>;
};

function App() {
  const [theme, setTheme] = useState<ThemeMode>(() => resolveInitialTheme());

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((current) => (current === 'light' ? 'dark' : 'light'));
  };

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <WebSocketProvider>
            <NotificationsProvider>
            <NotificationListener>
              <div className="min-h-screen bg-gray-50">
                <Navbar theme={theme} onToggleTheme={toggleTheme} />
                <Routes>
                  <Route path="/" element={<HomePage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/register" element={<RegisterPage />} />
                  <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                  <Route path="/reset-password" element={<ResetPasswordPage />} />
                  <Route path="/threads/:id" element={<ThreadDetailPage />} />
                  <Route
                    path="/threads/new"
                    element={
                      <ProtectedRoute>
                        <CreateThreadPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route path="/search" element={<SearchPage />} />
                  <Route path="/profile/:userId" element={<UserProfilePage />} />
                  <Route
                    path="/moderator"
                    element={
                      <ProtectedRoute>
                        <ModeratorPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/admin"
                    element={
                      <ProtectedRoute>
                        <AdminPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </div>
            </NotificationListener>
            </NotificationsProvider>
            <Toaster
              position="top-right"
              toastOptions={{
                duration: 3000,
                style: {
                  background: '#363636',
                  color: '#fff',
                },
              }}
            />
          </WebSocketProvider>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
