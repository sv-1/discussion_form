import React, { useState, useEffect, useRef } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { useThread, useCreateComment, useToggleThreadLike, useDeleteComment, useDeleteThread, useUpdateThread } from '@/hooks';
import { useThreadComments } from '@/hooks/useThreadComments';
import { useAuth } from '@/context';
import { commentsAPI, threadsAPI } from '@/api';
import type { ThreadLikedUser } from '@/types';
import { VirtualCommentList, CommentForm } from '@/features/comments';
import { Avatar, Spinner, Button } from '@/components/common';
import { formatRelativeTime } from '@/utils/helpers';
import toast from 'react-hot-toast';

const ThreadDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user, isAuthenticated, isModerator } = useAuth();
  const { data: thread, isLoading, error } = useThread(id);
  const createCommentMutation = useCreateComment(id!);
  const deleteCommentMutation = useDeleteComment(id!);
  const deleteThreadMutation = useDeleteThread();
  const updateThreadMutation = useUpdateThread(id!);
  const { like, unlike, isLoading: likeLoading } = useToggleThreadLike(id!);

  const [isEditingThread, setIsEditingThread] = useState(false);
  const [editTitle, setEditTitle] = useState('');
  const [editDescription, setEditDescription] = useState('');

  const isThreadOwner = user?.id === thread?.author.id;
  const canModifyThread = isThreadOwner || isModerator;

  const handleDeleteThread = async () => {
    if (confirm('Are you sure you want to delete this thread?')) {
      await deleteThreadMutation.mutateAsync(id!);
      navigate('/');
    }
  };

  const handleStartEditThread = () => {
    setEditTitle(thread?.title || '');
    setEditDescription(thread?.description || '');
    setIsEditingThread(true);
  };

  const handleSaveThreadEdit = async () => {
    await updateThreadMutation.mutateAsync({ title: editTitle, description: editDescription });
    setIsEditingThread(false);
  };

  // Liked-by popover state
  const [showLikedBy, setShowLikedBy] = useState(false);
  const [likedByUsers, setLikedByUsers] = useState<ThreadLikedUser[]>([]);
  const [likedByTotal, setLikedByTotal] = useState(0);
  const [likedByLoading, setLikedByLoading] = useState(false);
  const likedByRef = useRef<HTMLDivElement>(null);

  // Close popover on outside click
  useEffect(() => {
    if (!showLikedBy) return;
    const handler = (e: MouseEvent) => {
      if (likedByRef.current && !likedByRef.current.contains(e.target as Node)) {
        setShowLikedBy(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [showLikedBy]);

  const handleShowLikedBy = async () => {
    if (showLikedBy) { setShowLikedBy(false); return; }
    if (!id) return;
    setLikedByLoading(true);
    setShowLikedBy(true);
    try {
      const result = await threadsAPI.getLikes(id, { size: 20 });
      setLikedByUsers(result.items);
      setLikedByTotal(result.total);
    } catch {
      setLikedByUsers([]);
    } finally {
      setLikedByLoading(false);
    }
  };

  // Track which comments the current user has liked (local state)
  const [likedComments, setLikedComments] = useState<Set<string>>(new Set());
  
  // Track which comment is being replied to or edited
  const [replyToCommentId, setReplyToCommentId] = useState<string | null>(null);
  const [editCommentId, setEditCommentId] = useState<string | null>(null);

  // Get access token
  const token = localStorage.getItem('access_token');

  // Use thread comments hook with real-time updates
  const {
    flatComments,
    toggleExpand,
    expandAll,
    collapseAll,
    setCommentLikeCount,
    isConnected,
  } = useThreadComments({
    threadId: id!,
    initialComments: thread?.comments || [],
    token,
    enableWebSocket: isAuthenticated,
    currentUserId: user?.id || null,
  });

  const handleCommentSubmit = async (content: string, parentId?: string) => {
    if (!isAuthenticated) {
      toast.error('Please login to comment');
      navigate('/login');
      return;
    }

    await createCommentMutation.mutateAsync({
      content,
      parent_comment_id: parentId || null,
    });
    
    // Clear reply state after successful submission
    setReplyToCommentId(null);
  };
  
  const handleReply = (commentId: string) => {
    if (!isAuthenticated) {
      toast.error('Please login to reply');
      navigate('/login');
      return;
    }
    setReplyToCommentId(commentId);
  };
  
  const handleCancelReply = () => {
    setReplyToCommentId(null);
  };
  
  const handleEdit = (commentId: string) => {
    if (!isAuthenticated) {
      toast.error('Please login to edit');
      navigate('/login');
      return;
    }
    setEditCommentId(commentId);
  };
  
  const handleCancelEdit = () => {
    setEditCommentId(null);
  };
  
  const handleEditSubmit = async (commentId: string, content: string) => {
    if (!isAuthenticated) {
      toast.error('Please login to edit');
      navigate('/login');
      return;
    }

    try {
      await commentsAPI.update(commentId, { content });
      setEditCommentId(null);
      toast.success('Comment updated!');
    } catch (error) {
      toast.error('Failed to update comment');
    }
  };

  const handleToggleLike = () => {
    if (!isAuthenticated) {
      toast.error('Please login to like');
      navigate('/login');
      return;
    }

    if (thread?.liked_by_me) {
      unlike(undefined);
    } else {
      like(undefined);
    }
  };

  const handleCommentLike = async (commentId: string) => {
    if (!isAuthenticated) {
      toast.error('Please login to like');
      navigate('/login');
      return;
    }

    const isLiked = likedComments.has(commentId);

    try {
      // API returns updated count; websocket keeps all clients in sync.
      if (isLiked) {
        const response = await commentsAPI.unlike(commentId);
        setCommentLikeCount(commentId, response.count);
      } else {
        const response = await commentsAPI.like(commentId);
        setCommentLikeCount(commentId, response.count);
      }
      setLikedComments((prev) => {
        const next = new Set(prev);
        if (isLiked) {
          next.delete(commentId);
        } else {
          next.add(commentId);
        }
        return next;
      });
    } catch (error) {
      toast.error(isLiked ? 'Failed to unlike comment' : 'Failed to like comment');
    }
  };

  const handleDelete = async (commentId: string) => {
    if (confirm('Are you sure you want to delete this comment?')) {
      await deleteCommentMutation.mutateAsync(commentId);
    }
  };

  if (isLoading) {
    return (
      <div className="flex justify-center items-center min-h-screen">
        <Spinner size="lg" />
      </div>
    );
  }

  if (error || !thread) {
    return (
      <div className="max-w-4xl mx-auto py-8 px-4">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
          Thread not found or failed to load.
        </div>
        <Link to="/" className="text-primary-600 hover:text-primary-700 mt-4 inline-block">
          ← Back to home
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto py-8 px-4">
      {/* Back button */}
      <Link to="/" className="text-primary-600 hover:text-primary-700 mb-4 inline-block">
        ← Back to threads
      </Link>

      {/* Thread content */}
      <div className="bg-white rounded-lg shadow p-6 mb-6">
        {/* Thread header */}
        {isEditingThread ? (
          <div className="mb-4">
            <input
              className="w-full text-2xl font-bold border rounded-lg px-3 py-2 mb-2 focus:outline-none focus:ring-2 focus:ring-primary-500"
              value={editTitle}
              onChange={(e) => setEditTitle(e.target.value)}
            />
            <textarea
              className="w-full border rounded-lg px-3 py-2 mb-2 focus:outline-none focus:ring-2 focus:ring-primary-500"
              rows={5}
              value={editDescription}
              onChange={(e) => setEditDescription(e.target.value)}
            />
            <div className="flex gap-2">
              <Button onClick={handleSaveThreadEdit} disabled={updateThreadMutation.isPending}>
                Save
              </Button>
              <Button variant="ghost" onClick={() => setIsEditingThread(false)}>
                Cancel
              </Button>
            </div>
          </div>
        ) : (
          <div className="flex items-start justify-between mb-4">
            <h1 className="text-3xl font-bold text-gray-900">{thread.title}</h1>
            {canModifyThread && (
              <div className="flex gap-2 ml-4 shrink-0">
                {canModifyThread && (
                  <Button variant="ghost" size="sm" onClick={handleStartEditThread}>
                    Edit
                  </Button>
                )}
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleDeleteThread}
                  className="text-red-600 hover:text-red-700"
                >
                  Delete
                </Button>
              </div>
            )}
          </div>
        )}

        {/* Thread meta */}
        <div className="flex items-center gap-4 mb-4 text-sm text-gray-500">
          <div className="flex items-center gap-2">
            <Avatar
              name={thread.author.name}
              email={thread.author.email}
              avatarUrl={thread.author.avatar_url}
              size="sm"
            />
            <span>{thread.author.name || thread.author.email}</span>
          </div>
          <span>•</span>
          <span>{formatRelativeTime(thread.created_at)}</span>
          {isConnected && (
            <>
              <span>•</span>
              <span className="flex items-center gap-1 text-green-600">
                <span className="w-2 h-2 bg-green-600 rounded-full animate-pulse" />
                Live
              </span>
            </>
          )}
        </div>

        {/* Tags */}
        {thread.tags && thread.tags.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-4">
            {thread.tags.map((tag) => (
              <span
                key={tag}
                className="px-2 py-1 bg-primary-100 text-primary-700 text-xs rounded-full"
              >
                #{tag}
              </span>
            ))}
          </div>
        )}

        {/* Thread description */}
        {!isEditingThread && (
          <div className="prose max-w-none mb-6">
            <p className="text-gray-700 whitespace-pre-wrap">{thread.description}</p>
          </div>
        )}

        {/* Like button + liked-by popover */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleToggleLike}
            disabled={likeLoading}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-colors ${
              thread.liked_by_me
                ? 'bg-red-50 text-red-600 hover:bg-red-100'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            <svg
              className={`w-5 h-5 ${thread.liked_by_me ? 'fill-current' : ''}`}
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z"
              />
            </svg>
            <span>{thread.like_count}</span>
          </button>

          {/* Liked-by toggle — only show when there are likes */}
          {thread.like_count > 0 && (
            <div className="relative" ref={likedByRef}>
              <button
                onClick={handleShowLikedBy}
                className="text-sm text-gray-500 hover:text-primary-600 transition-colors underline-offset-2 hover:underline"
              >
                {showLikedBy ? 'Hide' : 'See who liked'}
              </button>

              {showLikedBy && (
                <div className="absolute left-0 top-8 z-20 bg-white border border-gray-200 rounded-xl shadow-lg w-64 max-h-72 overflow-y-auto">
                  <div className="px-3 py-2 border-b text-xs font-semibold text-gray-500 uppercase tracking-wide">
                    {likedByTotal} {likedByTotal === 1 ? 'person' : 'people'} liked this
                  </div>
                  {likedByLoading ? (
                    <div className="flex justify-center py-6 text-gray-400 text-sm">Loading…</div>
                  ) : likedByUsers.length === 0 ? (
                    <div className="py-4 text-center text-gray-400 text-sm">No one yet</div>
                  ) : (
                    <ul className="divide-y divide-gray-50">
                      {likedByUsers.map((u) => (
                        <li key={u.id} className="flex items-center gap-2 px-3 py-2">
                          {u.avatar_url ? (
                            <img
                              src={u.avatar_url}
                              alt={u.name || u.email}
                              className="w-7 h-7 rounded-full object-cover shrink-0"
                            />
                          ) : (
                            <div className="w-7 h-7 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center text-xs font-bold shrink-0">
                              {(u.name || u.email).charAt(0).toUpperCase()}
                            </div>
                          )}
                          <span className="text-sm text-gray-800 truncate">
                            {u.name || u.email}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Comments section */}
      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold text-gray-900">
            Comments ({thread.comment_count ?? flatComments.length})
          </h2>
          <div className="flex gap-2">
            <Button variant="ghost" size="sm" onClick={expandAll}>
              Expand All
            </Button>
            <Button variant="ghost" size="sm" onClick={collapseAll}>
              Collapse All
            </Button>
          </div>
        </div>

        {/* Comment form */}
        {isAuthenticated ? (
          <div className="mb-6">
            <CommentForm
              onSubmit={(content) => handleCommentSubmit(content)}
              placeholder="Share your thoughts..."
            />
          </div>
        ) : (
          <div className="mb-6 p-4 bg-gray-50 rounded-lg text-center">
            <p className="text-gray-600 mb-2">Please login to comment</p>
            <Link
              to="/login"
              className="text-primary-600 hover:text-primary-700 font-medium"
            >
              Login
            </Link>
          </div>
        )}

        {/* Virtual comments list */}
        <VirtualCommentList
          comments={flatComments}
          onToggleExpand={toggleExpand}
          onReply={handleReply}
          onEdit={handleEdit}
          onDelete={handleDelete}
          onLike={handleCommentLike}
          currentUserId={user?.id || null}
          threadAuthorId={thread?.author.id || null}
          isModerator={isModerator}
          likedComments={likedComments}
          replyToCommentId={replyToCommentId}
          editCommentId={editCommentId}
          onCancelReply={handleCancelReply}
          onCancelEdit={handleCancelEdit}
          onReplySubmit={handleCommentSubmit}
          onEditSubmit={handleEditSubmit}
          isAuthenticated={isAuthenticated}
        />
      </div>
    </div>
  );
};

export default ThreadDetailPage;
