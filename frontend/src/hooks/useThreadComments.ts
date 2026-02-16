import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useWebSocket } from '@/context';
import type {
  Comment,
  ThreadDetail,
  WSMessage,
} from '@/types';
import {
  insertCommentInTree,
  updateCommentInTree,
  deleteCommentInTree,
  updateCommentLikeCount,
  flattenComments,
  findCommentById,
  type FlatComment,
} from '@/utils/commentTree';

interface UseThreadCommentsOptions {
  threadId: string;
  initialComments: Comment[];
  token: string | null;
  enableWebSocket?: boolean;
  currentUserId?: string | null;
}

export function useThreadComments({
  threadId,
  initialComments,
  token,
  enableWebSocket = true,
  currentUserId = null,
}: UseThreadCommentsOptions) {
  const queryClient = useQueryClient();
  const [comments, setComments] = useState<Comment[]>(initialComments);
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());
  const initializedExpansionForThreadRef = useRef<string | null>(null);
  const { connect, disconnect, addMessageHandler, isConnected } = useWebSocket();

  // Reset expansion initialization when navigating to another thread.
  useEffect(() => {
    if (initializedExpansionForThreadRef.current !== threadId) {
      initializedExpansionForThreadRef.current = null;
      setExpandedIds(new Set());
    }
  }, [threadId]);

  // Sync with initialComments when they change (from React Query).
  // Initialize default expansion for root comments once per thread.
  useEffect(() => {
    setComments(initialComments);
    if (
      initializedExpansionForThreadRef.current !== threadId &&
      initialComments.length > 0
    ) {
      const rootIds = initialComments
        .filter((comment) => !comment.parent_comment_id)
        .map((comment) => comment.id);
      setExpandedIds(new Set(rootIds));
      initializedExpansionForThreadRef.current = threadId;
    }
  }, [initialComments, threadId]);

  // Connect to WebSocket when component mounts
  useEffect(() => {
    if (enableWebSocket && token) {
      connect(threadId, token);
      return () => disconnect();
    }
  }, [threadId, token, enableWebSocket, connect, disconnect]);

  // Handle WebSocket messages
  useEffect(() => {
    if (!enableWebSocket) return;

    const parseEvent = (message: WSMessage): {
      eventType: string;
      payload: Record<string, any>;
      actorUserId: string | null;
    } => {
      if (message.type === 'event' && typeof message.event === 'string') {
        return {
          eventType: message.event,
          payload: (message.payload as Record<string, any>) || {},
          actorUserId: message.actor?.user_id || null,
        };
      }
      return {
        eventType: message.type,
        payload: (message.payload as Record<string, any>) || message,
        actorUserId: message.actor?.user_id || null,
      };
    };

    const handleMessage = (message: WSMessage) => {
      const { eventType, payload, actorUserId } = parseEvent(message);
      switch (eventType) {
        case 'new_comment': {
          const newComment: Comment = {
            id: String(payload.comment_id),
            thread_id: String(payload.thread_id),
            parent_comment_id: payload.parent_comment_id
              ? String(payload.parent_comment_id)
              : null,
            author: {
              id: payload.author_id || actorUserId || '',
              name: payload.author_name || 'Unknown User',
              email: payload.author_email || '',
              avatar_url: payload.author_avatar_url || null,
            },
            content: String(payload.content || ''),
            depth: Number(payload.depth || 0),
            like_count: 0,
            reply_count: 0,
            replies: [],
            created_at: String(payload.created_at || new Date().toISOString()),
            updated_at: new Date().toISOString(),
            is_deleted: false,
          };

          setComments((prev) => {
            // Skip if already added (e.g. via React Query refetch racing with WS)
            if (findCommentById(prev, newComment.id)) return prev;
            return insertCommentInTree(prev, newComment);
          });

          // Auto-expand new root comment so it's immediately visible
          if (!newComment.parent_comment_id) {
            setExpandedIds((prev) => new Set([...prev, newComment.id]));
          } else {
            // Auto-expand parent so reply is visible
            setExpandedIds((prev) => new Set([...prev, newComment.parent_comment_id!]));
          }
          break;
        }

        case 'edit_comment': {
          const commentId = String(payload.comment_id || '');
          if (!commentId) {
            break;
          }
          setComments((prev) =>
            updateCommentInTree(prev, commentId, { content: String(payload.content || '') })
          );
          break;
        }

        case 'delete_comment': {
          const commentId = String(payload.comment_id || '');
          if (!commentId) {
            break;
          }
          setComments((prev) => deleteCommentInTree(prev, commentId));
          break;
        }

        case 'new_like':
        case 'unlike': {
          const targetType = String(payload.target_type || '');
          const likeCount = Number(payload.like_count || 0);
          const targetId = String(payload.target_id || '');

          if (targetType === 'comment' && targetId) {
            setComments((prev) =>
              updateCommentLikeCount(prev, targetId, likeCount)
            );
          }

          if (targetType === 'thread') {
            queryClient.setQueryData<ThreadDetail>(
              ['thread', threadId],
              (previous) => {
                if (!previous) {
                  return previous;
                }
                return {
                  ...previous,
                  like_count: likeCount,
                  liked_by_me:
                    actorUserId && currentUserId && actorUserId === currentUserId
                      ? eventType === 'new_like'
                      : previous.liked_by_me,
                };
              }
            );
          }
          break;
        }


      }
    };

    return addMessageHandler(handleMessage);
  }, [enableWebSocket, addMessageHandler, currentUserId, queryClient, threadId]);

  // Toggle comment expansion
  const toggleExpand = useCallback((commentId: string) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(commentId)) {
        next.delete(commentId);
      } else {
        next.add(commentId);
      }
      return next;
    });
  }, []);

  // Expand all comments
  const expandAll = useCallback(() => {
    const getAllIds = (comments: Comment[]): string[] => {
      return comments.flatMap((c) => [c.id, ...getAllIds(c.replies || [])]);
    };
    setExpandedIds(new Set(getAllIds(comments)));
  }, [comments]);

  // Collapse all comments
  const collapseAll = useCallback(() => {
    setExpandedIds(new Set());
  }, []);

  const setCommentLikeCount = useCallback((commentId: string, likeCount: number) => {
    setComments((prev) => updateCommentLikeCount(prev, commentId, likeCount));
  }, []);

  // Flatten comments for virtual scrolling
  const flatComments = useMemo<FlatComment[]>(() => {
    return flattenComments(comments, 0, expandedIds);
  }, [comments, expandedIds]);

  return {
    comments,
    flatComments,
    expandedIds,
    toggleExpand,
    expandAll,
    collapseAll,
    setCommentLikeCount,
    isConnected,
  };
}
