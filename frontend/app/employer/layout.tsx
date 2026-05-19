'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import EmployerSidebar from '@/components/employer/EmployerSidebar';
import { EmployerArikaProvider } from '@/contexts/EmployerArikaContext';
import { EmployerArikaOverlay } from '@/components/employer/EmployerArikaOverlay';

export default function EmployerLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace('/employer/auth/login');
    }
  }, [user, loading, router]);

  if (loading) {
    return (
      <div className="flex h-screen layout-background items-center justify-center">
        <div className="auth-spinner w-8 h-8" />
      </div>
    );
  }

  if (!user) return null;

  return (
    <EmployerArikaProvider>
      <div className="flex h-screen layout-background">
        <EmployerSidebar />
        <main className="flex flex-1 flex-col min-h-0 min-w-0 overflow-hidden">
          {children}
        </main>
      </div>
      <EmployerArikaOverlay />
    </EmployerArikaProvider>
  );
}
