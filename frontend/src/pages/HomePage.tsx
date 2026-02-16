import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useThreadList } from '@/hooks';
import { ThreadCard } from '@/features/threads/ThreadCard';
import { Spinner } from '@/components/common';
import type { ThreadSortBy } from '@/types';

const HomePage: React.FC = () => {
  const [sortBy, setSortBy] = useState<ThreadSortBy>('created_at');
  const [page, setPage] = useState(1);

  const { data, isLoading, error } = useThreadList({
    page,
    size: 10,
    sort_by: sortBy,
  });

  if (error) {
    return (
      <div className="max-w-4xl mx-auto py-8 px-4">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
          Failed to load threads. Please try again later.
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto py-8 px-4">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-3xl font-bold text-gray-900">Discussions</h1>
        <Link
          to="/threads/new"
          className="bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700 transition-colors"
        >
          New Thread
        </Link>
      </div>

      {/* Sort options */}
      <div className="flex gap-2 mb-4">
        <button
          onClick={() => setSortBy('created_at')}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            sortBy === 'created_at'
              ? 'bg-primary-600 text-white'
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
          }`}
        >
          Newest
        </button>
        <button
          onClick={() => setSortBy('likes')}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            sortBy === 'likes'
              ? 'bg-primary-600 text-white'
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
          }`}
        >
          Most Liked
        </button>
      </div>

      {/* Thread list */}
      {isLoading ? (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      ) : data && data.items.length > 0 ? (
        <div className="space-y-4">
          {data.items.map((thread) => (
            <ThreadCard key={thread.id} thread={thread} />
          ))}

          {/* Pagination */}
          {data.total > data.size && (
            <div className="flex justify-center gap-2 mt-8">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Previous
              </button>
              <span className="px-4 py-2 text-gray-700">
                Page {page} of {Math.ceil(data.total / data.size)}
              </span>
              <button
                onClick={() => setPage((p) => p + 1)}
                disabled={page >= Math.ceil(data.total / data.size)}
                className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          )}
        </div>
      ) : (
        <div className="text-center py-12 text-gray-500">
          <p>No threads yet. Start a discussion!</p>
        </div>
      )}
    </div>
  );
};

export default HomePage;
