import React, { useState } from 'react';

interface TagFilterProps {
  selectedTags: string[];
  onChange: (tags: string[]) => void;
}

export const TagFilter: React.FC<TagFilterProps> = ({ selectedTags, onChange }) => {
  const [inputValue, setInputValue] = useState('');
  const [error, setError] = useState('');

  const addTag = () => {
    const tag = inputValue.trim().toLowerCase().replace(/\s+/g, '-');
    if (tag.length < 2 || tag.length > 64) {
      setError('Tag must be 2-64 characters');
      return;
    }
    if (selectedTags.includes(tag)) {
      setError('Tag already added');
      return;
    }
    onChange([...selectedTags, tag]);
    setInputValue('');
    setError('');
  };

  const removeTag = (tag: string) => {
    onChange(selectedTags.filter((t) => t !== tag));
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      addTag();
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setInputValue(e.target.value);
    if (error) setError('');
  };

  return (
    <div>
      <div className="flex gap-2 mb-2">
        <input
          type="text"
          value={inputValue}
          onChange={handleInputChange}
          onKeyDown={handleKeyDown}
          placeholder="Filter by tag..."
          className="flex-1 px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
        />
        <button
          onClick={addTag}
          className="px-4 py-2 bg-primary-600 text-white text-sm rounded-lg hover:bg-primary-700 transition-colors"
        >
          Add
        </button>
      </div>
      {error && <p className="text-red-500 text-xs mb-2">{error}</p>}
      {selectedTags.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {selectedTags.map((tag) => (
            <span
              key={tag}
              className="inline-flex items-center gap-1 px-2 py-1 bg-primary-100 text-primary-700 text-xs rounded-full"
            >
              #{tag}
              <button
                onClick={() => removeTag(tag)}
                className="ml-1 text-primary-500 hover:text-primary-900 font-bold leading-none"
                aria-label={`Remove tag ${tag}`}
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
};
