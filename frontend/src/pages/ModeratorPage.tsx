import React, { useState, useEffect, useCallback } from 'react';
import { Link, Navigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '@/context';
import { useNotifications } from '@/hooks';
import { moderatorAPI } from '@/api/moderator';
import { Spinner } from '@/components/common';
import type { ModeratorQueueItem, ModeratorStats } from '@/types';

function formatRelative(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

const StatusBadge: React.FC<{ rawStatus: string }> = ({ rawStatus }) => {
  const map: Record<string, { label: string; cls: string }> = {
    pending: { label: 'Pending', cls: 'bg-yellow-100 text-yellow-800' },
    in_review: { label: 'In Review', cls: 'bg-blue-100 text-blue-800' },
    approved: { label: 'Approved', cls: 'bg-green-100 text-green-800' },
    rejected: { label: 'Rejected', cls: 'bg-red-100 text-red-800' },
  };
  const { label, cls } = map[rawStatus] ?? { label: rawStatus, cls: 'bg-gray-100 text-gray-700' };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${cls}`}>
      {label}
    </span>
  );
};

const ModeratorPage: React.FC = () => {
  const { isAuthenticated, isModerator } = useAuth();
  const { notifications } = useNotifications();

  const [items, setItems] = useState<ModeratorQueueItem[]>([]);
  const [stats, setStats] = useState<ModeratorStats | null>(null);
  const [filter, setFilter] = useState<'pending' | 'completed'>('pending');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [pendingItemId, setPendingItemId] = useState<string | null>(null);

  const PAGE_SIZE = 20;

  const fetchQueue = useCallback(async () => {
    setIsLoading(true);
    try {
      const [queueRes, statsRes] = await Promise.all([
        moderatorAPI.getQueue({ status: filter, page, size: PAGE_SIZE }),
        moderatorAPI.getStats(),
      ]);
      setItems(queueRes.items);
      setTotal(queueRes.total);
      setStats(statsRes);
    } catch {
      toast.error('Failed to load moderation queue');
    } finally {
      setIsLoading(false);
    }
  }, [filter, page]);

  useEffect(() => {
    fetchQueue();
  }, [fetchQueue]);

  // Auto-refresh queue when a new_thread notification arrives
  const lastNotification = notifications[0];
  useEffect(() => {
    if (lastNotification?.type === 'new_thread') {
      fetchQueue();
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastNotification]);

  const handleReview = async (item: ModeratorQueueItem, action: 'approved' | 'deleted') => {
    setPendingItemId(item.id);
    try {
      await moderatorAPI.reviewItem(item.id, action);
      toast.success(action === 'approved' ? 'Thread approved' : 'Thread rejected and removed');
      await fetchQueue();
    } catch {
      toast.error('Failed to review item');
    } finally {
      setPendingItemId(null);
    }
  };

  if (!isAuthenticated || !isModerator) {
    return <Navigate to="/" replace />;
  }

  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <div className="max-w-6xl mx-auto py-8 px-4">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-3xl font-bold text-gray-900">Moderator Dashboard</h1>
        <p className="text-gray-500 mt-1">Review threads submitted by users</p>
      </div>

      {/* Stats */}
      {stats && (
        <div className="grid grid-cols-3 gap-4 mb-6">
          <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 text-center">
            <div className="text-3xl font-bold text-yellow-700">{stats.pending_count}</div>
            <div className="text-sm text-yellow-600 mt-1">Pending Review</div>
          </div>
          <div className="bg-green-50 border border-green-200 rounded-lg p-4 text-center">
            <div className="text-3xl font-bold text-green-700">{stats.completed_count}</div>
            <div className="text-sm text-green-600 mt-1">Total Reviewed</div>
          </div>
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 text-center">
            <div className="text-3xl font-bold text-blue-700">{stats.reviewed_by_me}</div>
            <div className="text-sm text-blue-600 mt-1">Reviewed by Me</div>
          </div>
        </div>
      )}

      {/* Filter tabs + Refresh */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex gap-2">
          <button
            onClick={() => { setFilter('pending'); setPage(1); }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              filter === 'pending'
                ? 'bg-primary-600 text-white'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            Pending
            {stats && stats.pending_count > 0 && (
              <span className="ml-2 bg-yellow-400 text-yellow-900 text-xs rounded-full px-1.5 py-0.5">
                {stats.pending_count}
              </span>
            )}
          </button>
          <button
            onClick={() => { setFilter('completed'); setPage(1); }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              filter === 'completed'
                ? 'bg-primary-600 text-white'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            Completed
          </button>
        </div>
        <button
          onClick={fetchQueue}
          disabled={isLoading}
          className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 text-sm font-medium disabled:opacity-50"
        >
          {isLoading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {/* Queue table */}
      {isLoading ? (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      ) : items.length === 0 ? (
        <div className="text-center py-12 text-gray-500 bg-white rounded-lg border">
          <p className="text-lg">No {filter} items</p>
          <p className="text-sm mt-1">
            {filter === 'pending' ? 'All threads have been reviewed.' : 'No reviews completed yet.'}
          </p>
        </div>
      ) : (
        <div className="bg-white rounded-lg border overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Thread</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Author</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Submitted</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Status</th>
                <th className="text-right px-4 py-3 font-semibold text-gray-600">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {items.map((item) => {
                const isPending = item.raw_status === 'pending' || item.raw_status === 'in_review';
                const isProcessing = pendingItemId === item.id;
                return (
                  <tr
                    key={item.id}
                    className={`hover:bg-gray-50 transition-colors ${isProcessing ? 'opacity-50' : ''}`}
                  >
                    <td className="px-4 py-3 max-w-xs">
                      <Link
                        to={`/threads/${item.item_id}`}
                        className="font-medium text-primary-600 hover:text-primary-700 hover:underline line-clamp-1"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {item.thread_title ?? 'Unknown Thread'}
                      </Link>
                      {item.thread_description && (
                        <p className="text-gray-500 text-xs mt-0.5 line-clamp-2">
                          {item.thread_description.slice(0, 120)}
                          {item.thread_description.length > 120 ? '…' : ''}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-gray-700">
                      {item.thread_author_name ?? '—'}
                    </td>
                    <td className="px-4 py-3 text-gray-500 whitespace-nowrap">
                      {formatRelative(item.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge rawStatus={item.raw_status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      {isPending && (
                        <div className="flex justify-end gap-2">
                          <button
                            onClick={() => handleReview(item, 'approved')}
                            disabled={isProcessing}
                            className="px-3 py-1 bg-green-600 text-white rounded text-xs font-medium hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => handleReview(item, 'deleted')}
                            disabled={isProcessing}
                            className="px-3 py-1 bg-red-600 text-white rounded text-xs font-medium hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex justify-center items-center gap-2 mt-6">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed text-sm"
          >
            Previous
          </button>
          <span className="px-4 py-2 text-gray-700 text-sm">
            Page {page} of {totalPages} ({total} items)
          </span>
          <button
            onClick={() => setPage((p) => p + 1)}
            disabled={page >= totalPages}
            className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed text-sm"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
};

export default ModeratorPage;
