import { useMutation, useQueryClient } from '@tanstack/react-query';
import { commentsAPI } from '@/api';
import type { Comment, CommentCreate, CommentUpdate, ThreadDetail } from '@/types';
import toast from 'react-hot-toast';

function patchCommentLike(comments: Comment[], targetId: string, delta: number): Comment[] {
  return comments.map((c) => {
    if (c.id === targetId) {
      return { ...c, like_count: Math.max(0, c.like_count + delta) };
    }
    if (c.replies?.length) {
      return { ...c, replies: patchCommentLike(c.replies, targetId, delta) };
    }
    return c;
  });
}

export function useCreateComment(threadId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CommentCreate) => commentsAPI.create(threadId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['thread', threadId] });
      toast.success('Comment posted!');
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.error?.message || 'Failed to post comment');
    },
  });
}

export function useUpdateComment(commentId: string, threadId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CommentUpdate) => commentsAPI.update(commentId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['thread', threadId] });
      toast.success('Comment updated!');
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.error?.message || 'Failed to update comment');
    },
  });
}

export function useDeleteComment(threadId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (commentId: string) => commentsAPI.delete(commentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['thread', threadId] });
      toast.success('Comment deleted!');
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.error?.message || 'Failed to delete comment');
    },
  });
}

export function useToggleCommentLike(commentId: string, threadId: string) {
  const queryClient = useQueryClient();
  const key = ['thread', threadId];

  const applyOptimisticLike = async (delta: number) => {
    await queryClient.cancelQueries({ queryKey: key });
    const previous = queryClient.getQueryData<ThreadDetail>(key);
    if (previous) {
      queryClient.setQueryData<ThreadDetail>(key, {
        ...previous,
        comments: patchCommentLike(previous.comments, commentId, delta),
      });
    }
    return { previous };
  };

  const onError = (_err: unknown, _vars: unknown, context: { previous?: ThreadDetail } | undefined) => {
    if (context?.previous) {
      queryClient.setQueryData(key, context.previous);
    }
  };

  const likeMutation = useMutation({
    mutationFn: () => commentsAPI.like(commentId),
    onMutate: () => applyOptimisticLike(1),
    onError,
  });

  const unlikeMutation = useMutation({
    mutationFn: () => commentsAPI.unlike(commentId),
    onMutate: () => applyOptimisticLike(-1),
    onError,
  });

  return {
    like: likeMutation.mutate,
    unlike: unlikeMutation.mutate,
    isLoading: likeMutation.isPending || unlikeMutation.isPending,
  };
}
