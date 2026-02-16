import { Comment } from '@/types';

/**
 * Flatten nested comments into a list with proper ordering
 * This is used for virtual scrolling while maintaining nested structure visually
 */
export interface FlatComment extends Comment {
  level: number; // Visual nesting level
  isExpanded: boolean;
  hasChildren: boolean;
}

/**
 * Recursively flatten comment tree into array
 */
export function flattenComments(
  comments: Comment[],
  level: number = 0,
  expandedIds: Set<string> = new Set()
): FlatComment[] {
  const result: FlatComment[] = [];

  for (const comment of comments) {
    const hasChildren = comment.replies && comment.replies.length > 0;
    const isExpanded = expandedIds.has(comment.id);

    result.push({
      ...comment,
      level,
      isExpanded,
      hasChildren,
    });

    // Only include children if this comment is expanded
    if (hasChildren && isExpanded) {
      const childComments = flattenComments(
        comment.replies,
        level + 1,
        expandedIds
      );
      result.push(...childComments);
    }
  }

  return result;
}

/**
 * Build a tree structure from flat comment list
 */
export function buildCommentTree(comments: Comment[]): Comment[] {
  const commentMap = new Map<string, Comment>();
  const rootComments: Comment[] = [];

  // First pass: create map and initialize replies array
  comments.forEach((comment) => {
    commentMap.set(comment.id, { ...comment, replies: [] });
  });

  // Second pass: build tree structure
  comments.forEach((comment) => {
    const commentNode = commentMap.get(comment.id)!;
    
    if (comment.parent_comment_id === null) {
      rootComments.push(commentNode);
    } else {
      const parent = commentMap.get(comment.parent_comment_id);
      if (parent) {
        parent.replies.push(commentNode);
      } else {
        // If parent not found, treat as root
        rootComments.push(commentNode);
      }
    }
  });

  return rootComments;
}

/**
 * Insert a new comment into the tree at the correct position
 */
export function insertCommentInTree(
  comments: Comment[],
  newComment: Comment
): Comment[] {
  if (newComment.parent_comment_id === null) {
    // Root level comment - add to end (server orders by created_at asc)
    return [...comments, newComment];
  }

  // Find parent and insert as child
  return comments.map((comment) => {
    if (comment.id === newComment.parent_comment_id) {
      return {
        ...comment,
        replies: [newComment, ...(comment.replies || [])],
        reply_count: comment.reply_count + 1,
      };
    } else if (comment.replies && comment.replies.length > 0) {
      return {
        ...comment,
        replies: insertCommentInTree(comment.replies, newComment),
      };
    }
    return comment;
  });
}

/**
 * Update a comment in the tree
 */
export function updateCommentInTree(
  comments: Comment[],
  commentId: string,
  updates: Partial<Comment>
): Comment[] {
  return comments.map((comment) => {
    if (comment.id === commentId) {
      return { ...comment, ...updates };
    } else if (comment.replies && comment.replies.length > 0) {
      return {
        ...comment,
        replies: updateCommentInTree(comment.replies, commentId, updates),
      };
    }
    return comment;
  });
}

/**
 * Delete (mark as deleted) a comment in the tree
 */
export function deleteCommentInTree(
  comments: Comment[],
  commentId: string
): Comment[] {
  return comments.map((comment) => {
    if (comment.id === commentId) {
      return {
        ...comment,
        is_deleted: true,
        content: '[Deleted]',
      };
    } else if (comment.replies && comment.replies.length > 0) {
      return {
        ...comment,
        replies: deleteCommentInTree(comment.replies, commentId),
      };
    }
    return comment;
  });
}

/**
 * Update like count for a comment in the tree
 */
export function updateCommentLikeCount(
  comments: Comment[],
  commentId: string,
  likeCount: number
): Comment[] {
  return comments.map((comment) => {
    if (comment.id === commentId) {
      return { ...comment, like_count: likeCount };
    } else if (comment.replies && comment.replies.length > 0) {
      return {
        ...comment,
        replies: updateCommentLikeCount(comment.replies, commentId, likeCount),
      };
    }
    return comment;
  });
}

/**
 * Get total comment count including nested replies
 */
export function getTotalCommentCount(comments: Comment[]): number {
  return comments.reduce((count, comment) => {
    return count + 1 + getTotalCommentCount(comment.replies || []);
  }, 0);
}

/**
 * Find a comment by ID in the tree
 */
export function findCommentById(
  comments: Comment[],
  commentId: string
): Comment | null {
  for (const comment of comments) {
    if (comment.id === commentId) {
      return comment;
    }
    if (comment.replies && comment.replies.length > 0) {
      const found = findCommentById(comment.replies, commentId);
      if (found) return found;
    }
  }
  return null;
}
