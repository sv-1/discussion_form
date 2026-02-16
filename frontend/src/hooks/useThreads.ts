import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { threadsAPI } from '@/api';
import type {
  ThreadListParams,
  ThreadCreate,
  ThreadUpdate,
  ThreadDetail,
} from '@/types';
import toast from 'react-hot-toast';

export function useThreadList(params: ThreadListParams = {}) {
  return useQuery({
    queryKey: ['threads', params],
    queryFn: () => threadsAPI.list(params),
    staleTime: 30000, // cache for 30 seconds
    // Keep showing the current page while the next page/filter is loading
    placeholderData: (prev) => prev,
  });
}

export function useThread(threadId: string | undefined) {
  return useQuery({
    queryKey: ['thread', threadId],
    queryFn: () => threadsAPI.get(threadId!),
    enabled: !!threadId,
    staleTime: 10000,
  });
}

export function useCreateThread() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: ThreadCreate) => threadsAPI.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['threads'] });
      toast.success('Thread created successfully!');
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.error?.message || 'Failed to create thread');
    },
  });
}

export function useUpdateThread(threadId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: ThreadUpdate) => threadsAPI.update(threadId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['thread', threadId] });
      queryClient.invalidateQueries({ queryKey: ['threads'] });
      toast.success('Thread updated successfully!');
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.error?.message || 'Failed to update thread');
    },
  });
}

export function useDeleteThread() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (threadId: string) => threadsAPI.delete(threadId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['threads'] });
      toast.success('Thread deleted successfully!');
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.error?.message || 'Failed to delete thread');
    },
  });
}

export function useToggleThreadLike(threadId: string) {
  const queryClient = useQueryClient();
  const key = ['thread', threadId];

  const applyOptimisticLike = async (liked: boolean) => {
    await queryClient.cancelQueries({ queryKey: key });
    const previous = queryClient.getQueryData<ThreadDetail>(key);
    if (previous) {
      queryClient.setQueryData<ThreadDetail>(key, {
        ...previous,
        like_count: liked ? previous.like_count + 1 : Math.max(0, previous.like_count - 1),
        liked_by_me: liked,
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
    mutationFn: () => threadsAPI.like(threadId),
    onMutate: () => applyOptimisticLike(true),
    onError,
  });

  const unlikeMutation = useMutation({
    mutationFn: () => threadsAPI.unlike(threadId),
    onMutate: () => applyOptimisticLike(false),
    onError,
  });

  return {
    like: likeMutation.mutate,
    unlike: unlikeMutation.mutate,
    isLoading: likeMutation.isPending || unlikeMutation.isPending,
  };
}
