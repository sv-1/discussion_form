// Mention types
export interface MentionUser {
  id: string;
  name: string;
  avatar_url: string | null;
}

// User types
export type UserRole = 'admin' | 'moderator' | 'member';

export interface User {
  id: string;
  email: string;
  name: string | null;
  avatar_url: string | null;
  bio: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  roles: UserRole[];
}

// Moderator types
export interface ModeratorQueueItem {
  id: string;
  item_type: string;
  item_id: string;
  action: string;
  status: 'pending' | 'completed';
  raw_status: string;
  moderator_id: string | null;
  created_at: string;
  completed_at: string | null;
  thread_title: string | null;
  thread_author_name: string | null;
  thread_description: string | null;
}

export interface ModeratorQueueResponse {
  items: ModeratorQueueItem[];
  page: number;
  size: number;
  total: number;
}

export interface ModeratorStats {
  pending_count: number;
  completed_count: number;
  reviewed_by_me: number;
  last_reviewed_at: string | null;
}

// Admin types
export interface AdminUser {
  id: string;
  email: string;
  name: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  roles: Array<{ id: string; name: string; description: string | null }>;
}

export interface AdminUserListResponse {
  items: AdminUser[];
  total: number;
  page: number;
  size: number;
}

export interface RoleAssignmentResponse {
  user_id: string;
  role: { id: string; name: string; description: string | null };
  assigned_at: string;
  assigned_by: string | null;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in?: number;
}

// Auth response that includes user data to avoid a separate /users/me call
export interface AuthResponse extends AuthTokens {
  user: User;
}

export interface LoginRequest {
  username: string; // email
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  name: string;
}

// Thread types
export interface ThreadAuthor {
  id: string;
  name: string | null;
  email: string;
  avatar_url: string | null;
}

export interface Thread {
  id: string;
  title: string;
  description: string;
  author: ThreadAuthor;
  tags: string[];
  like_count: number;
  comment_count: number;
  created_at: string;
  updated_at: string;
  is_deleted: boolean;
}

export interface ThreadCreate {
  title: string;
  description: string;
  tags: string[];
}

export interface ThreadUpdate {
  title?: string;
  description?: string;
  tags?: string[];
}

export type ThreadSortBy = 'created_at' | 'likes';

export interface ThreadListParams {
  page?: number;
  size?: number;
  sort_by?: ThreadSortBy;
  tags?: string[];
}

export interface ThreadListResponse {
  items: Thread[];
  total: number;
  page: number;
  size: number;
}

// Comment types
export interface CommentAuthor {
  id: string;
  name: string | null;
  email: string;
  avatar_url: string | null;
}

export interface Comment {
  id: string;
  thread_id: string;
  parent_comment_id: string | null;
  author: CommentAuthor;
  content: string;
  depth: number;
  like_count: number;
  reply_count: number;
  replies: Comment[];
  created_at: string;
  updated_at: string;
  is_deleted: boolean;
}

export interface CommentCreate {
  content: string;
  parent_comment_id?: string | null;
}

export interface CommentUpdate {
  content: string;
}

// Thread Detail with nested comments
export interface ThreadDetail extends Thread {
  comments: Comment[];
  liked_by_me: boolean;
}

// WebSocket Message types
export interface WSMessage {
  type: string;
  event?: string;
  payload?: Record<string, any>;
  actor?: {
    user_id?: string;
  };
  timestamp?: string;
  [key: string]: any;
}

export interface WSConnectedMessage extends WSMessage {
  type: 'connected';
  connection_id: string;
  user_id: string;
  thread_room: string;
  user_room: string;
}

export interface WSNewCommentMessage extends WSMessage {
  type: 'new_comment';
  thread_id: string;
  comment_id: string;
  content: string;
  parent_comment_id: string | null;
  depth: number;
}

export interface WSEditCommentMessage extends WSMessage {
  type: 'edit_comment';
  thread_id: string;
  comment_id: string;
  content: string;
}

export interface WSDeleteCommentMessage extends WSMessage {
  type: 'delete_comment';
  thread_id: string;
  comment_id: string;
  is_deleted: boolean;
}

export interface WSLikeMessage extends WSMessage {
  type: 'new_like' | 'unlike';
  thread_id: string;
  target_type: 'thread' | 'comment';
  target_id: string;
  like_count: number;
}

export interface WSErrorMessage extends WSMessage {
  type: 'error';
  code: string;
  message: string;
  reconnect: boolean;
}

// Pagination
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

// API Error
export interface APIError {
  error: {
    code: string;
    message: string;
    correlation_id?: string;
    details?: Array<{
      loc: string[];
      msg: string;
      type: string;
    }>;
  };
}

// Public user profile types
export interface PublicUserProfile {
  id: string;
  name: string | null;
  avatar_url: string | null;
  bio: string | null;
}

export interface UserThreadsResponse {
  items: Thread[];
  total: number;
  page: number;
  size: number;
}

// Like types
export interface LikeResponse {
  liked: boolean;
  count: number;
}

// Search types
export interface SearchParams {
  q?: string;
  page?: number;
  size?: number;
  tags?: string[];
  author?: string;
}

export interface SearchThreadAuthor {
  id: string;
  email: string;
  name: string | null;
}

export interface SearchResult {
  id: string;
  title: string;
  description: string;
  author: SearchThreadAuthor;
  tags: string[];
  created_at: string;
  relevance: number;
  highlight_title: string;
  highlight_description: string;
}

export interface SearchResponse {
  query: string;
  items: SearchResult[];
  total: number;
  page: number;
  size: number;
}

// Thread likes
export interface ThreadLikedUser {
  id: string;
  name: string | null;
  email: string;
  avatar_url: string | null;
}

export interface ThreadLikeUsersResponse {
  items: ThreadLikedUser[];
  total: number;
  page: number;
  size: number;
}
