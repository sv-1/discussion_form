import React, { useState } from 'react';
import type { FlatComment } from '@/utils/commentTree';
import { Avatar } from '@/components/common';
import { formatRelativeTime } from '@/utils/helpers';
import { CommentForm } from './CommentForm';

const MENTION_REGEX = /(?<![\\w@])@([A-Za-z0-9_]{2,50})/g;

function renderContentWithMentions(text: string): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  // Reset regex state
  MENTION_REGEX.lastIndex = 0;

  while ((match = MENTION_REGEX.exec(text)) !== null) {
    // Text before the mention
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    // The mention itself
    parts.push(
      <span
        key={match.index}
        className="text-primary-600 font-medium"
      >
        @{match[1]}
      </span>
    );
    lastIndex = match.index + match[0].length;
  }

  // Remaining text
  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return parts;
}

interface CommentItemProps {
  comment: FlatComment;
  level: number;
  isExpanded: boolean;
  hasChildren: boolean;
  onToggleExpand: (commentId: string) => void;
  onReply: (commentId: string) => void;
  onEdit: (commentId: string) => void;
  onDelete: (commentId: string) => void;
  onLike: (commentId: string) => void;
  currentUserId: string | null;
  threadAuthorId?: string | null;
  isModerator?: boolean;
  isLiked?: boolean;
  isReplying?: boolean;
  isEditing?: boolean;
  onCancelReply?: () => void;
  onCancelEdit?: () => void;
  onReplySubmit?: (content: string, parentId?: string) => Promise<void>;
  onEditSubmit?: (commentId: string, content: string) => Promise<void>;
  isAuthenticated?: boolean;
}

export const CommentItem = React.memo<CommentItemProps>(
  ({
    comment,
    level,
    isExpanded,
    hasChildren,
    onToggleExpand,
    onReply,
    onEdit,
    onDelete,
    onLike,
    currentUserId,
    threadAuthorId = null,
    isModerator = false,
    isLiked = false,
    isReplying = false,
    isEditing = false,
    onCancelReply,
    onCancelEdit,
    onReplySubmit,
    onEditSubmit,
  }) => {
    const [showActions, setShowActions] = useState(false);
    const isOwnComment = currentUserId === comment.author.id;
    const isThreadOwner = currentUserId === threadAuthorId;
    const canModify = isOwnComment || isThreadOwner || isModerator;

    // Use deterministic inline indentation so deeper levels always render correctly.
    // Dynamic Tailwind classes (e.g. ml-${...}) are not generated at build time.
    const indentPx = Math.min(level, 8) * 16;
    const nestedContainerClass = level > 0 ? 'border-l-2 border-gray-200 pl-4' : '';

    return (
      <div
        className={`py-3 ${nestedContainerClass}`}
        style={level > 0 ? { marginLeft: `${indentPx}px` } : undefined}
        onMouseEnter={() => setShowActions(true)}
        onMouseLeave={() => setShowActions(false)}
      >
        <div className="flex gap-3">
          {/* Avatar */}
          <Avatar
            name={comment.author.name}
            email={comment.author.email}
            avatarUrl={comment.author.avatar_url}
            size="sm"
          />

          {/* Content */}
          <div className="flex-1 min-w-0">
            {/* Author and timestamp */}
            <div className="flex items-center gap-2 mb-1">
              <span className="font-medium text-gray-900 text-sm">
                {comment.author.name || comment.author.email}
              </span>
              <span className="text-xs text-gray-500">
                {formatRelativeTime(comment.created_at)}
              </span>
              {comment.is_deleted && (
                <span className="text-xs text-red-500">[Deleted]</span>
              )}
            </div>

            {/* Comment content */}
            {isEditing && onEditSubmit && onCancelEdit ? (
              <div className="mb-2">
                <CommentForm
                  onSubmit={(content) => onEditSubmit(comment.id, content)}
                  onCancel={onCancelEdit}
                  placeholder="Edit your comment..."
                  initialValue={comment.content}
                  submitLabel="Save"
                />
              </div>
            ) : (
              <div className="text-gray-700 text-sm mb-2 break-words">
                {comment.is_deleted ? (
                  <span className="italic text-gray-400">This comment has been deleted</span>
                ) : (
                  <p className="whitespace-pre-wrap">{renderContentWithMentions(comment.content)}</p>
                )}
              </div>
            )}

            {/* Actions */}
            <div className="flex items-center gap-4 text-xs">
              {/* Like button */}
              <button
                onClick={() => onLike(comment.id)}
                className={`flex items-center gap-1 transition-colors ${
                  isLiked
                    ? 'text-red-500 hover:text-red-600'
                    : 'text-gray-500 hover:text-primary-600'
                }`}
              >
                <svg
                  className="w-4 h-4"
                  fill={isLiked ? 'currentColor' : 'none'}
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
                <span className="font-medium">{comment.like_count}</span>
              </button>

              {/* Reply button - allow replies up to depth 5 (creates depth 6, but we hide reply button there) */}
              {!comment.is_deleted && comment.depth < 6 && (
                <button
                  onClick={() => onReply(comment.id)}
                  className="text-gray-500 hover:text-primary-600 transition-colors"
                >
                  Reply
                </button>
              )}

              {/* Expand/Collapse button */}
              {hasChildren && (
                <button
                  onClick={() => onToggleExpand(comment.id)}
                  className="text-gray-500 hover:text-primary-600 transition-colors"
                >
                  {isExpanded ? 'Hide replies' : 'Show replies'}
                </button>
              )}

              {/* Edit/Delete buttons (for own comments or thread owner) */}
              {showActions && canModify && !comment.is_deleted && (
                <>
                  <button
                    onClick={() => onEdit(comment.id)}
                    className="text-gray-500 hover:text-primary-600 transition-colors"
                  >
                    Edit
                  </button>
                  <button
                    onClick={() => onDelete(comment.id)}
                    className="text-gray-500 hover:text-red-600 transition-colors"
                  >
                    Delete
                  </button>
                </>
              )}
            </div>
            
            {/* Inline reply form */}
            {isReplying && onReplySubmit && onCancelReply && (
              <div className="mt-3 p-3 bg-gray-50 rounded-lg border border-gray-200">
                <div className="mb-2 text-xs text-gray-600">
                  Replying to {comment.author.name || comment.author.email}...
                </div>
                <CommentForm
                  onSubmit={(content) => onReplySubmit(content, comment.id)}
                  parentCommentId={comment.id}
                  onCancel={onCancelReply}
                  placeholder="Write your reply..."
                  submitLabel="Post Reply"
                />
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }
);

CommentItem.displayName = 'CommentItem';
