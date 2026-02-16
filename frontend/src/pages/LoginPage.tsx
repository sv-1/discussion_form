import React from 'react';
import { LoginForm } from '@/features/auth';

const LoginPage: React.FC = () => {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 py-12 px-4">
      <LoginForm />
    </div>
  );
};

export default LoginPage;
