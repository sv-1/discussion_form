import React, { useRef, useEffect } from 'react';
import { useVirtualizer } from '@tanstack/react-virtual';
import type { FlatComment } from '@/utils/commentTree';
import { CommentItem } from './CommentItem';

interface VirtualCommentListProps {
  comments: FlatComment[];
  onToggleExpand: (commentId: string) => void;
  onReply: (commentId: string) => void;
  onEdit: (commentId: string) => void;
  onDelete: (commentId: string) => void;
  onLike: (commentId: string ) => void;
  currentUserId: string | null;
  threadAuthorId?: string | null;
  isModerator?: boolean;
  likedComments?: Set<string>;
  replyToCommentId?: string | null;
  editCommentId?: string | null;
  onCancelReply?: () => void;
  onCancelEdit?: () => void;
  onReplySubmit?: (content: string, parentId?: string) => Promise<void>;
  onEditSubmit?: (commentId: string, content: string) => Promise<void>;
  isAuthenticated?: boolean;
}

export const VirtualCommentList = React.memo<VirtualCommentListProps>(
  ({ 
    comments, 
    onToggleExpand, 
    onReply, 
    onEdit, 
    onDelete, 
    onLike, 
    currentUserId,
    threadAuthorId = null,
    isModerator = false,
    likedComments = new Set(),
    replyToCommentId = null,
    editCommentId = null,
    onCancelReply,
    onCancelEdit,
    onReplySubmit,
    onEditSubmit,
    isAuthenticated = false,
  }) => {
    const parentRef = useRef<HTMLDivElement>(null);

    // Virtual scrolling configuration
    const virtualizer = useVirtualizer({
      count: comments.length,
      getScrollElement: () => parentRef.current,
      estimateSize: () => 150, // Estimated row height
      overscan: 10, // Number of items to render outside visible area
    });

    // Scroll restoration
    useEffect(() => {
      const savedScrollPos = sessionStorage.getItem('comment-scroll-position');
      if (savedScrollPos && parentRef.current) {
        parentRef.current.scrollTop = parseInt(savedScrollPos, 10);
      }

      return () => {
        if (parentRef.current) {
          sessionStorage.setItem(
            'comment-scroll-position',
            parentRef.current.scrollTop.toString()
          );
        }
      };
    }, []);

    if (comments.length === 0) {
      return (
        <div className="text-center py-12 text-gray-500">
          <p>No comments yet. Be the first to comment!</p>
        </div>
      );
    }

    return (
      <div
        ref={parentRef}
        className="h-[600px] overflow-auto"
        style={{
          scrollBehavior: 'smooth',
        }}
      >
        <div
          style={{
            height: `${virtualizer.getTotalSize()}px`,
            width: '100%',
            position: 'relative',
          }}
        >
          {virtualizer.getVirtualItems().map((virtualItem) => {
            const comment = comments[virtualItem.index];
            return (
              <div
                key={virtualItem.key}
                data-index={virtualItem.index}
                ref={virtualizer.measureElement}
                style={{
                  position: 'absolute',
                  top: 0,
                  left: 0,
                  width: '100%',
                  transform: `translateY(${virtualItem.start}px)`,
                }}
              >
                <CommentItem
                  comment={comment}
                  level={comment.level}
                  isExpanded={comment.isExpanded}
                  hasChildren={comment.hasChildren}
                  onToggleExpand={onToggleExpand}
                  onReply={onReply}
                  onEdit={onEdit}
                  onDelete={onDelete}
                  onLike={onLike}
                  currentUserId={currentUserId}
                  threadAuthorId={threadAuthorId}
                  isModerator={isModerator}
                  isLiked={likedComments.has(comment.id)}
                  isReplying={replyToCommentId === comment.id}
                  isEditing={editCommentId === comment.id}
                  onCancelReply={onCancelReply}
                  onCancelEdit={onCancelEdit}
                  onReplySubmit={onReplySubmit}
                  onEditSubmit={onEditSubmit}
                  isAuthenticated={isAuthenticated}
                />
              </div>
            );
          })}
        </div>
      </div>
    );
  }
);

VirtualCommentList.displayName = 'VirtualCommentList';
