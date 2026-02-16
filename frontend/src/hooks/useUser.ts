import { useQuery } from '@tanstack/react-query';
import { usersAPI } from '@/api/users';

export function useUserProfile(userId: string | undefined) {
  return useQuery({
    queryKey: ['user', userId],
    queryFn: () => usersAPI.getPublicProfile(userId!),
    enabled: !!userId,
    staleTime: 30000,
  });
}

export function useUserThreads(userId: string | undefined, page = 1) {
  return useQuery({
    queryKey: ['user-threads', userId, page],
    queryFn: () => usersAPI.getUserThreads(userId!, { page, size: 20 }),
    enabled: !!userId,
    staleTime: 30000,
  });
}
