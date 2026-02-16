import React from 'react';
import { Link } from 'react-router-dom';
import type { Thread } from '@/types';
import { Avatar } from '@/components/common';
import { formatRelativeTime, truncate } from '@/utils/helpers';

interface ThreadCardProps {
  thread: Thread;
}

export const ThreadCard = React.memo<ThreadCardProps>(({ thread }) => {
  return (
    <Link
      to={`/threads/${thread.id}`}
      className="block bg-white rounded-lg shadow hover:shadow-md transition-shadow p-6"
    >
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <h3 className="text-xl font-semibold text-gray-900 mb-2 hover:text-primary-600">
            {thread.title}
          </h3>
          <p className="text-gray-600 mb-3 line-clamp-2">
            {truncate(thread.description, 200)}
          </p>

          {/* Tags */}
          {thread.tags && thread.tags.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-3">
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

          {/* Meta info */}
          <div className="flex items-center gap-4 text-sm text-gray-500">
            <div className="flex items-center gap-2">
              <Avatar
                name={thread.author.name}
                email={thread.author.email}
                avatarUrl={thread.author.avatar_url}
                size="sm"
              />
              <Link
                to={`/profile/${thread.author.id}`}
                onClick={(e) => e.stopPropagation()}
                className="hover:underline hover:text-gray-700"
              >
                {thread.author.name || thread.author.email}
              </Link>
            </div>
            <span>•</span>
            <span>{formatRelativeTime(thread.created_at)}</span>
            <span>•</span>
            <span className="flex items-center gap-1">
              <svg
                className="w-4 h-4"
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
              {thread.like_count}
            </span>
            <span>•</span>
            <span className="flex items-center gap-1">
              <svg
                className="w-4 h-4"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
                />
              </svg>
              {thread.comment_count}
            </span>
          </div>
        </div>
      </div>
    </Link>
  );
});

ThreadCard.displayName = 'ThreadCard';
