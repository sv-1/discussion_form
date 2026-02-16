import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { searchAPI } from '@/api';
import type { SearchResult } from '@/types';
import { Spinner } from '@/components/common';
import { formatRelativeTime } from '@/utils/helpers';

const PAGE_SIZE = 10;

function Highlight({ html }: { html: string }) {
  const safe = html.replace(/<(?!\/?mark>)[^>]+>/gi, '');
  return (
    <span
      className="[&_mark]:bg-yellow-200 [&_mark]:rounded-sm [&_mark]:px-0.5"
      dangerouslySetInnerHTML={{ __html: safe }}
    />
  );
}

const SearchPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [results, setResults] = useState<SearchResult[]>([]);
  const [total, setTotal] = useState(0);
  const [queryEchoed, setQueryEchoed] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  const query = (searchParams.get('q') || '').trim();
  const authorFilter = (searchParams.get('author') || '').trim();
  const tagFilters = useMemo(() => {
    const tags = searchParams
      .getAll('tags')
      .map((value) => value.trim())
      .filter(Boolean);
    if (tags.length > 0) {
      return tags;
    }
    const legacyTag = (searchParams.get('tag') || '').trim();
    return legacyTag ? [legacyTag] : [];
  }, [searchParams]);
  const page = Number(searchParams.get('page') || '1');

  const hasActiveCriteria = Boolean(query || authorFilter || tagFilters.length > 0);

  const displayQuery = useMemo(() => {
    if (queryEchoed) {
      return queryEchoed;
    }
    if (query) {
      return query;
    }
    const parts: string[] = [];
    if (authorFilter) {
      parts.push(`@${authorFilter}`);
    }
    if (tagFilters.length > 0) {
      parts.push(tagFilters.map((tag) => `#${tag}`).join(' '));
    }
    return parts.join(' ').trim();
  }, [query, queryEchoed, authorFilter, tagFilters]);

  const runSearch = useCallback(async () => {
    if (!hasActiveCriteria) {
      setResults([]);
      setTotal(0);
      setQueryEchoed('');
      return;
    }

    setIsLoading(true);
    setError('');
    try {
      const response = await searchAPI.search({
        q: query || undefined,
        author: authorFilter || undefined,
        tags: tagFilters.length > 0 ? tagFilters : undefined,
        page,
        size: PAGE_SIZE,
      });
      setResults(response.items);
      setTotal(response.total);
      setQueryEchoed(response.query);
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Search failed. Please try again.');
      setResults([]);
      setTotal(0);
    } finally {
      setIsLoading(false);
    }
  }, [hasActiveCriteria, query, authorFilter, tagFilters, page]);

  useEffect(() => {
    runSearch();
  }, [runSearch]);

  const totalPages = Math.ceil(total / PAGE_SIZE);

  const setFilters = (next: { author?: string; tags?: string[]; page?: number }) => {
    const params = new URLSearchParams();
    if (query) {
      params.set('q', query);
    }

    const nextAuthor = (next.author ?? authorFilter).trim();
    if (nextAuthor) {
      params.set('author', nextAuthor);
    }

    const nextTags = next.tags ?? tagFilters;
    for (const tag of nextTags) {
      const normalized = tag.trim();
      if (normalized) {
        params.append('tags', normalized);
      }
    }

    const nextPage = next.page ?? 1;
    if (nextPage > 1) {
      params.set('page', String(nextPage));
    }
    setSearchParams(params, { replace: true });
  };

  return (
    <div className="max-w-4xl mx-auto py-8 px-4">
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Search Threads</h1>

      {!hasActiveCriteria && (
        <div className="text-center py-16 text-gray-400">
          <p>Use the top search bar to search by content, #tag, or @author.</p>
        </div>
      )}

      {hasActiveCriteria && !isLoading && !error && (
        <div className="text-sm text-gray-500 mb-4">
          {total === 0
            ? `No results for "${displayQuery || 'your filters'}"`
            : `${total} result${total !== 1 ? 's' : ''} for "${displayQuery || 'your filters'}"`}
        </div>
      )}

      {isLoading && (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      )}

      {error && !isLoading && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm mb-4">
          {error}
        </div>
      )}

      {!isLoading && !error && hasActiveCriteria && results.length === 0 && (
        <div className="text-center py-16 text-gray-500">
          <svg className="mx-auto w-12 h-12 mb-3 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={1.5}
              d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z"
            />
          </svg>
          <p className="font-medium">No threads found</p>
          <p className="text-sm mt-1">Try a shorter or different keyword.</p>
        </div>
      )}

      {!isLoading && results.length > 0 && (
        <div className="space-y-4">
          {results.map((result) => (
            <Link
              key={result.id}
              to={`/threads/${result.id}`}
              className="block bg-white rounded-lg shadow hover:shadow-md transition-shadow p-5"
            >
              <h2 className="text-lg font-semibold text-gray-900 mb-1">
                <Highlight html={result.highlight_title || result.title} />
              </h2>

              <p className="text-sm text-gray-600 line-clamp-2 mb-3">
                <Highlight html={result.highlight_description || result.description} />
              </p>

              <div className="flex flex-wrap items-center gap-3 text-xs text-gray-400">
                <span className="flex items-center gap-1">
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"
                    />
                  </svg>
                  <button
                    type="button"
                    onClick={(event) => {
                      event.preventDefault();
                      const author = result.author.name || result.author.email;
                      setFilters({ author, page: 1 });
                    }}
                    className="hover:text-primary-600 hover:underline transition-colors"
                  >
                    {result.author.name || result.author.email}
                  </button>
                </span>

                <span>&bull;</span>
                <span>{formatRelativeTime(result.created_at)}</span>

                {result.tags.length > 0 && (
                  <>
                    <span>&bull;</span>
                    <div className="flex gap-1 flex-wrap">
                      {result.tags.map((tag) => (
                        <button
                          key={tag}
                          type="button"
                          onClick={(event) => {
                            event.preventDefault();
                            const nextTags = Array.from(new Set([...tagFilters, tag]));
                            setFilters({ tags: nextTags, page: 1 });
                          }}
                          className="px-2 py-0.5 bg-primary-50 text-primary-600 rounded-full hover:bg-primary-100 transition-colors"
                        >
                          #{tag}
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}

      {totalPages > 1 && !isLoading && (
        <div className="flex justify-center items-center gap-4 mt-8">
          <button
            onClick={() => setFilters({ page: page - 1 })}
            disabled={page === 1}
            className="px-4 py-2 rounded-lg border text-sm disabled:opacity-40 hover:bg-gray-50 transition-colors"
          >
            &larr; Previous
          </button>
          <span className="text-sm text-gray-600">
            Page {page} of {totalPages}
          </span>
          <button
            onClick={() => setFilters({ page: page + 1 })}
            disabled={page === totalPages}
            className="px-4 py-2 rounded-lg border text-sm disabled:opacity-40 hover:bg-gray-50 transition-colors"
          >
            Next &rarr;
          </button>
        </div>
      )}
    </div>
  );
};

export default SearchPage;
