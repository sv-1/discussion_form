import React from 'react';
import { getInitials, getAvatarColor } from '@/utils/helpers';

interface AvatarProps {
  name: string | null;
  email: string;
  avatarUrl: string | null;
  size?: 'sm' | 'md' | 'lg';
}

export const Avatar = React.memo<AvatarProps>(({ name, email, avatarUrl, size = 'md' }) => {
  const sizes = {
    sm: 'w-8 h-8 text-xs',
    md: 'w-10 h-10 text-sm',
    lg: 'w-12 h-12 text-base',
  };

  const initials = getInitials(name, email);
  const colorClass = getAvatarColor(email);

  if (avatarUrl) {
    return (
      <img
        src={avatarUrl}
        alt={name || email}
        className={`${sizes[size]} rounded-full object-cover`}
      />
    );
  }

  return (
    <div
      className={`${sizes[size]} ${colorClass} rounded-full flex items-center justify-center text-white font-semibold`}
    >
      {initials}
    </div>
  );
});

Avatar.displayName = 'Avatar';
