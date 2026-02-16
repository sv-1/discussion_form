import React, { useState } from 'react';
import { useParams } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { useUserProfile, useUserThreads } from '@/hooks/useUser';
import { ThreadCard } from '@/features/threads/ThreadCard';
import { Spinner, Button } from '@/components/common';
import { useAuth } from '@/context';
import { authAPI } from '@/api';
import toast from 'react-hot-toast';

type Tab = 'profile' | 'password' | 'threads';

// Large avatar with optional image
const ProfileAvatar: React.FC<{ name: string | null; email: string; avatarUrl: string | null }> = ({
  name,
  email,
  avatarUrl,
}) => {
  const initials = (name || email || '?').slice(0, 2).toUpperCase();
  const colors = ['bg-blue-500', 'bg-green-500', 'bg-purple-500', 'bg-pink-500', 'bg-indigo-500'];
  const color = colors[email.charCodeAt(0) % colors.length];

  if (avatarUrl) {
    return (
      <img
        src={avatarUrl}
        alt={name || email}
        className="w-24 h-24 rounded-full object-cover ring-4 ring-white shadow-md"
      />
    );
  }
  return (
    <div
      className={`w-24 h-24 rounded-full ${color} ring-4 ring-white shadow-md flex items-center justify-center text-white text-3xl font-bold`}
    >
      {initials}
    </div>
  );
};

const UserProfilePage: React.FC = () => {
  const { userId } = useParams<{ userId: string }>();
  const { user: currentUser, setUserData } = useAuth();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<Tab>('profile');
  const [page, setPage] = useState(1);

  // Profile edit state
  const [editName, setEditName] = useState('');
  const [editBio, setEditBio] = useState('');
  const [editAvatarUrl, setEditAvatarUrl] = useState('');
  const [isEditingProfile, setIsEditingProfile] = useState(false);
  const [isSavingProfile, setIsSavingProfile] = useState(false);

  // Password change state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwErrors, setPwErrors] = useState<{ current?: string; new?: string; confirm?: string }>({});
  const [isSavingPw, setIsSavingPw] = useState(false);

  const { data: profile, isLoading: profileLoading, error: profileError } = useUserProfile(userId);
  const { data: threadsData, isLoading: threadsLoading } = useUserThreads(userId, page);

  const isOwnProfile = !!currentUser && currentUser.id === userId;

  // ── Profile edit ─────────────────────────────────────────────────────────
  const handleStartEditProfile = () => {
    setEditName(profile?.name || '');
    setEditBio(profile?.bio || '');
    setEditAvatarUrl(profile?.avatar_url || '');
    setIsEditingProfile(true);
  };

  const handleSaveProfile = async () => {
    // Only send fields that actually changed so we never re-submit an
    // unchanged avatar URL that might not pass backend validation.
    const originalName = profile?.name || '';
    const originalBio = profile?.bio || '';
    const originalAvatar = profile?.avatar_url || '';

    const payload: { name?: string; bio?: string; avatar_url?: string } = {};
    if (editName.trim() !== originalName) payload.name = editName.trim() || undefined;
    if (editBio.trim() !== originalBio) payload.bio = editBio.trim() || undefined;
    if (editAvatarUrl.trim() !== originalAvatar) payload.avatar_url = editAvatarUrl.trim() || undefined;

    if (Object.keys(payload).length === 0) {
      setIsEditingProfile(false);
      return;
    }

    setIsSavingProfile(true);
    try {
      const updated = await authAPI.updateMe(payload);
      // Apply the returned user directly — no extra GET /users/me needed
      setUserData(updated);
      queryClient.setQueryData(['user', userId], {
        id: updated.id,
        name: updated.name,
        avatar_url: updated.avatar_url,
        bio: updated.bio,
      });
      toast.success('Profile updated!');
      setIsEditingProfile(false);
    } catch (err: any) {
      toast.error(err?.response?.data?.error?.message || 'Failed to update profile');
    } finally {
      setIsSavingProfile(false);
    }
  };

  // ── Password change ───────────────────────────────────────────────────────
  const validatePassword = () => {
    const errs: typeof pwErrors = {};
    if (!currentPassword) errs.current = 'Current password is required';
    if (!newPassword) errs.new = 'New password is required';
    else if (newPassword.length < 8) errs.new = 'Password must be at least 8 characters';
    if (!confirmPassword) errs.confirm = 'Please confirm your new password';
    else if (newPassword !== confirmPassword) errs.confirm = 'Passwords do not match';
    setPwErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validatePassword()) return;
    setIsSavingPw(true);
    try {
      await authAPI.changePassword(currentPassword, newPassword);
      toast.success('Password changed successfully!');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setPwErrors({});
    } catch (err: any) {
      toast.error(err?.response?.data?.error?.message || 'Failed to change password');
    } finally {
      setIsSavingPw(false);
    }
  };

  // ── Loading / error ───────────────────────────────────────────────────────
  if (profileLoading) {
    return (
      <div className="flex justify-center py-16">
        <Spinner size="lg" />
      </div>
    );
  }

  if (profileError || !profile) {
    return (
      <div className="max-w-3xl mx-auto py-8 px-4">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
          User not found.
        </div>
      </div>
    );
  }

  const totalPages = threadsData ? Math.ceil(threadsData.total / threadsData.size) : 1;

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="max-w-3xl mx-auto py-8 px-4">

      {/* Hero header */}
      <div className="bg-white rounded-xl shadow p-6 mb-6">
        <div className="flex flex-col sm:flex-row items-center sm:items-start gap-5">
          <ProfileAvatar
            name={profile.name}
            email={profile.id}
            avatarUrl={profile.avatar_url}
          />
          <div className="flex-1 text-center sm:text-left">
            <h1 className="text-2xl font-bold text-gray-900">{profile.name || 'Anonymous'}</h1>
            {profile.bio && (
              <p className="text-gray-500 mt-1 text-sm">{profile.bio}</p>
            )}
            <p className="text-xs text-gray-400 mt-1">
              {threadsData ? `${threadsData.total} thread${threadsData.total !== 1 ? 's' : ''}` : ''}
            </p>
          </div>
          {isOwnProfile && !isEditingProfile && (
            <Button variant="ghost" size="sm" onClick={handleStartEditProfile}>
              Edit Profile
            </Button>
          )}
        </div>
      </div>

      {/* Tabs — only show Password tab for own profile */}
      <div className="flex border-b border-gray-200 mb-6">
        {(['profile', 'threads'] as Tab[]).concat(isOwnProfile ? ['password'] : []).map((t) => (
          <button
            key={t}
            onClick={() => { setTab(t); setIsEditingProfile(false); }}
            className={`px-5 py-2.5 text-sm font-medium border-b-2 transition-colors capitalize ${
              tab === t
                ? 'border-primary-600 text-primary-600'
                : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
            }`}
          >
            {t === 'profile' ? 'Profile' : t === 'password' ? 'Change Password' : 'Threads'}
          </button>
        ))}
      </div>

      {/* ── Tab: Profile ── */}
      {tab === 'profile' && (
        <div className="bg-white rounded-xl shadow p-6">
          {isEditingProfile ? (
            <div className="space-y-5">
              <h2 className="text-lg font-semibold text-gray-900">Edit Profile</h2>

              {/* Avatar preview + URL input */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Avatar</label>
                <div className="flex items-center gap-4 mb-2">
                  {editAvatarUrl ? (
                    <img
                      src={editAvatarUrl}
                      alt="preview"
                      className="w-16 h-16 rounded-full object-cover border"
                      onError={(e) => { (e.target as HTMLImageElement).style.display = 'none'; }}
                    />
                  ) : (
                    <div className="w-16 h-16 rounded-full bg-gray-100 flex items-center justify-center text-gray-400 text-xs border">
                      No image
                    </div>
                  )}
                  <div className="flex-1">
                    <input
                      type="url"
                      value={editAvatarUrl}
                      onChange={(e) => setEditAvatarUrl(e.target.value)}
                      placeholder="https://example.com/photo.jpg"
                      className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
                    />
                    <p className="text-xs text-gray-400 mt-1">Paste any public image URL (must start with https://)</p>
                  </div>
                </div>
              </div>

              {/* Name */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Display Name</label>
                <input
                  type="text"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  placeholder="Your name"
                  className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
              </div>

              {/* Bio */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Bio</label>
                <textarea
                  value={editBio}
                  onChange={(e) => setEditBio(e.target.value)}
                  placeholder="Tell everyone a little about yourself…"
                  rows={3}
                  className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 resize-none"
                />
              </div>

              <div className="flex gap-3 pt-1">
                <Button onClick={handleSaveProfile} isLoading={isSavingProfile}>
                  Save Changes
                </Button>
                <Button variant="ghost" onClick={() => setIsEditingProfile(false)}>
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <p className="text-xs uppercase tracking-wide text-gray-400 font-medium mb-1">Display Name</p>
                <p className="text-gray-900">{profile.name || <span className="text-gray-400 italic">Not set</span>}</p>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-gray-400 font-medium mb-1">Bio</p>
                <p className="text-gray-900 whitespace-pre-wrap">
                  {profile.bio || <span className="text-gray-400 italic">Not set</span>}
                </p>
              </div>
              {isOwnProfile && (
                <div className="pt-2">
                  <Button variant="ghost" size="sm" onClick={handleStartEditProfile}>
                    Edit Profile
                  </Button>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ── Tab: Change Password (own profile only) ── */}
      {tab === 'password' && isOwnProfile && (
        <div className="bg-white rounded-xl shadow p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-5">Change Password</h2>
          <form onSubmit={handleChangePassword} className="space-y-4 max-w-sm">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Current Password</label>
              <input
                type="password"
                value={currentPassword}
                onChange={(e) => { setCurrentPassword(e.target.value); setPwErrors((p) => ({ ...p, current: undefined })); }}
                placeholder="••••••••"
                autoComplete="current-password"
                className={`w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 ${pwErrors.current ? 'border-red-400' : ''}`}
              />
              {pwErrors.current && <p className="text-red-500 text-xs mt-1">{pwErrors.current}</p>}
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">New Password</label>
              <input
                type="password"
                value={newPassword}
                onChange={(e) => { setNewPassword(e.target.value); setPwErrors((p) => ({ ...p, new: undefined })); }}
                placeholder="••••••••"
                autoComplete="new-password"
                className={`w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 ${pwErrors.new ? 'border-red-400' : ''}`}
              />
              {pwErrors.new && <p className="text-red-500 text-xs mt-1">{pwErrors.new}</p>}
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Confirm New Password</label>
              <input
                type="password"
                value={confirmPassword}
                onChange={(e) => { setConfirmPassword(e.target.value); setPwErrors((p) => ({ ...p, confirm: undefined })); }}
                placeholder="••••••••"
                autoComplete="new-password"
                className={`w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 ${pwErrors.confirm ? 'border-red-400' : ''}`}
              />
              {pwErrors.confirm && <p className="text-red-500 text-xs mt-1">{pwErrors.confirm}</p>}
            </div>
            <Button type="submit" isLoading={isSavingPw} className="w-full">
              Change Password
            </Button>
          </form>
        </div>
      )}

      {/* ── Tab: Threads ── */}
      {tab === 'threads' && (
        <div>
          {threadsLoading ? (
            <div className="flex justify-center py-8">
              <Spinner />
            </div>
          ) : threadsData && threadsData.items.length > 0 ? (
            <div className="space-y-4">
              {threadsData.items.map((thread) => (
                <ThreadCard key={thread.id} thread={thread} />
              ))}
              {totalPages > 1 && (
                <div className="flex justify-center items-center gap-4 mt-6">
                  <button
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className="px-4 py-2 rounded-lg border text-sm disabled:opacity-40 hover:bg-gray-50"
                  >
                    ← Previous
                  </button>
                  <span className="text-sm text-gray-600">Page {page} of {totalPages}</span>
                  <button
                    onClick={() => setPage((p) => p + 1)}
                    disabled={page >= totalPages}
                    className="px-4 py-2 rounded-lg border text-sm disabled:opacity-40 hover:bg-gray-50"
                  >
                    Next →
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-16 text-gray-400">
              <p>No threads posted yet.</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default UserProfilePage;
