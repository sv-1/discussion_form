import React, { useState, useEffect, useCallback } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '@/context';
import { adminAPI } from '@/api';
import type { AdminUser } from '@/types';
import toast from 'react-hot-toast';

const ROLE_OPTIONS = ['member', 'moderator', 'admin'] as const;
type RoleOption = (typeof ROLE_OPTIONS)[number];

const ROLE_BADGE_COLORS: Record<string, string> = {
  admin: 'bg-red-100 text-red-700',
  moderator: 'bg-yellow-100 text-yellow-700',
  member: 'bg-green-100 text-green-700',
};

const AdminPage: React.FC = () => {
  const { isAdmin, isLoading: authLoading } = useAuth();

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [filterRole, setFilterRole] = useState('');
  const [filterEmail, setFilterEmail] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  // Per-user state while an assign/remove action is in flight
  const [pendingUserId, setPendingUserId] = useState<string | null>(null);

  const fetchUsers = useCallback(async () => {
    setIsLoading(true);
    try {
      const result = await adminAPI.listUsers({
        page,
        size: pageSize,
        role: filterRole || undefined,
        email: filterEmail || undefined,
      });
      setUsers(result.items);
      setTotal(result.total);
    } catch {
      toast.error('Failed to load users');
    } finally {
      setIsLoading(false);
    }
  }, [page, pageSize, filterRole, filterEmail]);

  useEffect(() => {
    if (isAdmin) fetchUsers();
  }, [isAdmin, fetchUsers]);

  const handleAssignRole = async (userId: string, roleName: RoleOption) => {
    setPendingUserId(userId);
    try {
      await adminAPI.assignRole(userId, roleName);
      toast.success(`Role "${roleName}" assigned`);
      await fetchUsers();
    } catch (err: any) {
      toast.error(err?.response?.data?.error?.message || 'Failed to assign role');
    } finally {
      setPendingUserId(null);
    }
  };

  const handleRemoveRole = async (userId: string, roleId: string, roleName: string) => {
    if (!confirm(`Remove role "${roleName}" from this user?`)) return;
    setPendingUserId(userId);
    try {
      await adminAPI.removeRole(userId, roleId);
      toast.success(`Role "${roleName}" removed`);
      await fetchUsers();
    } catch (err: any) {
      toast.error(err?.response?.data?.error?.message || 'Failed to remove role');
    } finally {
      setPendingUserId(null);
    }
  };

  const totalPages = Math.ceil(total / pageSize);

  // While auth is resolving, render nothing
  if (authLoading) return null;

  // Non-admins get redirected
  if (!isAdmin) return <Navigate to="/" replace />;

  return (
    <div className="max-w-6xl mx-auto py-8 px-4">
      <h1 className="text-3xl font-bold text-gray-900 mb-6">Admin Panel — User Management</h1>

      {/* Filters */}
      <div className="bg-white rounded-lg shadow p-4 mb-6 flex flex-wrap gap-4">
        <input
          type="text"
          placeholder="Filter by email…"
          value={filterEmail}
          onChange={(e) => { setFilterEmail(e.target.value); setPage(1); }}
          className="border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 w-60"
        />
        <select
          value={filterRole}
          onChange={(e) => { setFilterRole(e.target.value); setPage(1); }}
          className="border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="">All roles</option>
          {ROLE_OPTIONS.map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
        <button
          onClick={fetchUsers}
          className="bg-primary-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-primary-700 transition-colors"
        >
          Refresh
        </button>
      </div>

      {/* Table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        {isLoading ? (
          <div className="flex justify-center items-center py-16 text-gray-500">Loading…</div>
        ) : users.length === 0 ? (
          <div className="flex justify-center items-center py-16 text-gray-500">No users found</div>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">User</th>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">Status</th>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">Roles</th>
                <th className="px-4 py-3 text-left font-semibold text-gray-700">Promote / Demote</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {users.map((u) => {
                const isPending = pendingUserId === u.id;
                const currentRoleNames = u.roles.map((r) => r.name);
                return (
                  <tr key={u.id} className={isPending ? 'opacity-50 pointer-events-none' : ''}>
                    {/* User info */}
                    <td className="px-4 py-3">
                      <div className="font-medium text-gray-900">{u.name || '—'}</div>
                      <div className="text-gray-500 text-xs">{u.email}</div>
                    </td>

                    {/* Active / inactive */}
                    <td className="px-4 py-3">
                      <span
                        className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${
                          u.is_active ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'
                        }`}
                      >
                        {u.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>

                    {/* Current roles with remove buttons */}
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {u.roles.length === 0 ? (
                          <span className="text-gray-400 text-xs">No roles</span>
                        ) : (
                          u.roles.map((role) => (
                            <span
                              key={role.id}
                              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${
                                ROLE_BADGE_COLORS[role.name] || 'bg-gray-100 text-gray-600'
                              }`}
                            >
                              {role.name}
                              <button
                                title={`Remove ${role.name}`}
                                onClick={() => handleRemoveRole(u.id, role.id, role.name)}
                                className="ml-0.5 hover:text-red-600 transition-colors leading-none"
                              >
                                ×
                              </button>
                            </span>
                          ))
                        )}
                      </div>
                    </td>

                    {/* Assign role buttons */}
                    <td className="px-4 py-3">
                      <div className="flex gap-2">
                        {ROLE_OPTIONS.filter((r) => !currentRoleNames.includes(r)).map((role) => (
                          <button
                            key={role}
                            onClick={() => handleAssignRole(u.id, role)}
                            className={`px-3 py-1 rounded text-xs font-medium border transition-colors ${
                              role === 'admin'
                                ? 'border-red-300 text-red-600 hover:bg-red-50'
                                : role === 'moderator'
                                ? 'border-yellow-300 text-yellow-700 hover:bg-yellow-50'
                                : 'border-green-300 text-green-700 hover:bg-green-50'
                            }`}
                          >
                            + {role}
                          </button>
                        ))}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex justify-center items-center gap-4 mt-6">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-4 py-2 rounded-lg border text-sm disabled:opacity-40 hover:bg-gray-50 transition-colors"
          >
            ← Previous
          </button>
          <span className="text-sm text-gray-600">
            Page {page} of {totalPages} ({total} users)
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="px-4 py-2 rounded-lg border text-sm disabled:opacity-40 hover:bg-gray-50 transition-colors"
          >
            Next →
          </button>
        </div>
      )}
    </div>
  );
};

export default AdminPage;
