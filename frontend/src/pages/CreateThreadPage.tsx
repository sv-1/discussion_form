import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useCreateThread } from '@/hooks';
import { Button, Input, TextArea } from '@/components/common';
import { useAuth } from '@/context';
import toast from 'react-hot-toast';

const CreateThreadPage: React.FC = () => {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [tags, setTags] = useState('');
  const [errors, setErrors] = useState<{ title?: string; description?: string }>({});

  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const createMutation = useCreateThread();

  React.useEffect(() => {
    if (!isAuthenticated) {
      toast.error('Please login to create a thread');
      navigate('/login');
    }
  }, [isAuthenticated, navigate]);

  const validate = () => {
    const newErrors: typeof errors = {};

    if (!title.trim()) {
      newErrors.title = 'Title is required';
    } else if (title.trim().length < 5) {
      newErrors.title = 'Title must be at least 5 characters';
    }

    if (!description.trim()) {
      newErrors.description = 'Description is required';
    } else if (description.trim().length < 10) {
      newErrors.description = 'Description must be at least 10 characters';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!validate()) return;

    const tagList = tags
      .split(',')
      .map((tag) => tag.trim())
      .filter((tag) => tag.length > 0);

    try {
      const result = await createMutation.mutateAsync({
        title: title.trim(),
        description: description.trim(),
        tags: tagList,
      });

      navigate(`/threads/${result.id}`);
    } catch (error) {
      // Error handling done by mutation
    }
  };

  return (
    <div className="max-w-3xl mx-auto py-8 px-4">
      <h1 className="text-3xl font-bold text-gray-900 mb-6">Create New Thread</h1>

      <form onSubmit={handleSubmit} className="bg-white rounded-lg shadow p-6 space-y-6">
        <Input
          label="Title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          error={errors.title}
          placeholder="What's your discussion about?"
          maxLength={255}
        />

        <TextArea
          label="Description"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          error={errors.description}
          placeholder="Provide more details..."
          rows={8}
        />

        <div>
          <Input
            label="Tags (comma-separated)"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="react, typescript, help"
          />
          <p className="mt-1 text-sm text-gray-500">
            Add tags to help others find your thread
          </p>
        </div>

        <div className="flex gap-3">
          <Button type="submit" isLoading={createMutation.isPending}>
            Create Thread
          </Button>
          <Button
            type="button"
            variant="ghost"
            onClick={() => navigate('/')}
          >
            Cancel
          </Button>
        </div>
      </form>
    </div>
  );
};

export default CreateThreadPage;
