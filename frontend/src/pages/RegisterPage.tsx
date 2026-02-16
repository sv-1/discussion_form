import React from 'react';
import { RegisterForm } from '@/features/auth';

const RegisterPage: React.FC = () => {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 py-12 px-4">
      <RegisterForm />
    </div>
  );
};

export default RegisterPage;
