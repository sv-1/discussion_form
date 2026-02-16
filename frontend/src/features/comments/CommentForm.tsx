import React, { useState, useRef, useCallback, useEffect } from 'react';
import { Button, TextArea } from '@/components/common';
import { Avatar } from '@/components/common';
import { usersAPI } from '@/api/users';
import type { MentionUser } from '@/types';

interface CommentFormProps {
  onSubmit: (content: string, parentId?: string) => Promise<void>;
  parentCommentId?: string | null;
  onCancel?: () => void;
  placeholder?: string;
  initialValue?: string;
  submitLabel?: string;
}

export const CommentForm = React.memo<CommentFormProps>(
  ({
    onSubmit,
    parentCommentId = null,
    onCancel,
    placeholder = 'Write a comment...',
    initialValue = '',
    submitLabel = 'Post Comment',
  }) => {
    const [content, setContent] = useState(initialValue);
    const [isSubmitting, setIsSubmitting] = useState(false);

    // Mention autocomplete state
    const [mentionQuery, setMentionQuery] = useState<string | null>(null);
    const [mentionResults, setMentionResults] = useState<MentionUser[]>([]);
    const [mentionIndex, setMentionIndex] = useState(0);
    const [mentionStart, setMentionStart] = useState(0);
    const textareaRef = useRef<HTMLTextAreaElement>(null);
    const dropdownRef = useRef<HTMLDivElement>(null);
    const debounceRef = useRef<ReturnType<typeof setTimeout>>();

    // Detect @mention trigger on input change
    const handleChange = useCallback((e: React.ChangeEvent<HTMLTextAreaElement>) => {
      const value = e.target.value;
      setContent(value);

      const cursorPos = e.target.selectionStart;
      const textBeforeCursor = value.slice(0, cursorPos);
      const mentionMatch = textBeforeCursor.match(/@([A-Za-z0-9_]{0,50})$/);

      if (mentionMatch) {
        const query = mentionMatch[1];
        setMentionStart(cursorPos - query.length - 1);
        setMentionQuery(query);
        setMentionIndex(0);
      } else {
        setMentionQuery(null);
        setMentionResults([]);
      }
    }, []);

    // Fetch mention suggestions with debounce
    useEffect(() => {
      if (mentionQuery === null || mentionQuery.length === 0) {
        setMentionResults([]);
        return;
      }

      if (debounceRef.current) clearTimeout(debounceRef.current);

      debounceRef.current = setTimeout(async () => {
        try {
          const results = await usersAPI.searchUsers(mentionQuery);
          setMentionResults(results);
          setMentionIndex(0);
        } catch {
          setMentionResults([]);
        }
      }, 200);

      return () => {
        if (debounceRef.current) clearTimeout(debounceRef.current);
      };
    }, [mentionQuery]);

    // Insert mention into textarea
    const insertMention = useCallback((user: MentionUser) => {
      const nameToken = user.name.replace(/\s+/g, '_');
      const before = content.slice(0, mentionStart);
      const after = content.slice(mentionStart + (mentionQuery?.length ?? 0) + 1);
      const newContent = `${before}@${nameToken} ${after}`;
      setContent(newContent);
      setMentionQuery(null);
      setMentionResults([]);

      requestAnimationFrame(() => {
        const textarea = textareaRef.current;
        if (textarea) {
          const cursorPos = before.length + nameToken.length + 2;
          textarea.focus();
          textarea.setSelectionRange(cursorPos, cursorPos);
        }
      });
    }, [content, mentionStart, mentionQuery]);

    // Keyboard navigation in dropdown
    const handleKeyDown = useCallback((e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (mentionResults.length === 0) return;

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setMentionIndex((i) => (i + 1) % mentionResults.length);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setMentionIndex((i) => (i - 1 + mentionResults.length) % mentionResults.length);
      } else if (e.key === 'Enter' || e.key === 'Tab') {
        e.preventDefault();
        insertMention(mentionResults[mentionIndex]);
      } else if (e.key === 'Escape') {
        setMentionQuery(null);
        setMentionResults([]);
      }
    }, [mentionResults, mentionIndex, insertMention]);

    const handleSubmit = async (e: React.FormEvent) => {
      e.preventDefault();
      if (!content.trim()) return;

      setIsSubmitting(true);
      try {
        await onSubmit(content, parentCommentId || undefined);
        setContent('');
      } catch (error) {
        console.error('Failed to submit comment:', error);
      } finally {
        setIsSubmitting(false);
      }
    };

    return (
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="relative">
          <TextArea
            ref={textareaRef}
            value={content}
            onChange={handleChange}
            onKeyDown={mentionResults.length > 0 ? handleKeyDown : undefined}
            placeholder={placeholder}
            rows={4}
            disabled={isSubmitting}
            className="resize-none"
          />

          {/* Mention autocomplete dropdown */}
          {mentionResults.length > 0 && (
            <div
              ref={dropdownRef}
              className="absolute z-50 left-0 mt-1 w-64 bg-white rounded-lg shadow-lg border border-gray-200 overflow-hidden"
            >
              {mentionResults.map((user, index) => (
                <button
                  key={user.id}
                  type="button"
                  className={`w-full flex items-center gap-2 px-3 py-2 text-sm text-left transition-colors ${
                    index === mentionIndex
                      ? 'bg-primary-50 text-primary-700'
                      : 'hover:bg-gray-50 text-gray-700'
                  }`}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    insertMention(user);
                  }}
                  onMouseEnter={() => setMentionIndex(index)}
                >
                  <Avatar
                    name={user.name}
                    email=""
                    avatarUrl={user.avatar_url}
                    size="sm"
                  />
                  <span className="font-medium truncate">{user.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="flex gap-2">
          <Button
            type="submit"
            disabled={!content.trim() || isSubmitting}
            isLoading={isSubmitting}
          >
            {submitLabel}
          </Button>
          {onCancel && (
            <Button type="button" variant="ghost" onClick={onCancel}>
              Cancel
            </Button>
          )}
        </div>
      </form>
    );
  }
);

CommentForm.displayName = 'CommentForm';
