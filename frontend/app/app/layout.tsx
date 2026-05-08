'use client';

import React, { useState, useCallback, useEffect, useMemo, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import Sidebar from '@/components/sidebar/Sidebar';
import { useAuth } from '@/hooks/useAuth';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { STORAGE_KEYS } from '@/hooks/useChat';
import { AppShellProvider } from '@/contexts/AppShellContext';
import { ProfileProvider } from '@/contexts/ProfileContext';
import PageTransition from '@/components/layout/PageTransition';
import { AkiraProvider } from '@/contexts/AkiraContext';
import AkiraOverlay from '@/components/voice/AkiraOverlay';
import { Menu, X } from 'lucide-react';

function AppLayout({ children }: { children: React.ReactNode }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isMobile, setIsMobile] = useState(false);
  const [fileUploadTrigger, setFileUploadTrigger] = useState<File | null>(null);
  const [sessionId, setSessionId] = useState<string>('');
  const [chatRemountKey, setChatRemountKey] = useState(0);

  const router = useRouter();
  const searchParams = useSearchParams();
  const { loading: authLoading, user } = useAuth();

  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768);
      if (window.innerWidth >= 768) setMobileMenuOpen(false);
    };
    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  const handleNewChat = useCallback(() => {
    if (typeof window !== 'undefined') {
      // P2.4: Use STORAGE_KEYS from useChat to keep this list in sync.
      sessionStorage.setItem(STORAGE_KEYS.forceNewChat, 'true');
      localStorage.removeItem(STORAGE_KEYS.sessionId);
      sessionStorage.removeItem(STORAGE_KEYS.chatSessionState);
      sessionStorage.removeItem(STORAGE_KEYS.legacyChatMessages);
      sessionStorage.removeItem(STORAGE_KEYS.legacyChatArtifacts);
      setSessionId('');
      // Client navigation does not remount the chat route when already on /app/chat,
      // so bump a key consumed by ChatPage to force ChatInterface (and useChat) to remount.
      setChatRemountKey((k) => k + 1);
      router.push('/app/chat');
    }
  }, [router]);

  const handleFileUpload = useCallback((file: File) => {
    setFileUploadTrigger(file);
    setTimeout(() => setFileUploadTrigger(null), 100);
  }, []);

  const shellValue = useMemo(() => ({
    sessionId,
    setSessionId,
    fileUploadTrigger,
    setFileUploadTrigger,
    chatRemountKey,
    onNewChat: handleNewChat,
  }), [sessionId, fileUploadTrigger, chatRemountKey, handleNewChat]);

  // Fire referral conversion once per signup — reads code stored by LandingPage on ?ref=
  useEffect(() => {
    if (!user) return;
    const code = localStorage.getItem('referral_code');
    if (!code) return;
    apiClient('/referral/convert', { method: 'POST', body: JSON.stringify({ code }) })
      .then(() => localStorage.removeItem('referral_code'))
      .catch((err) => { if (!isApiAbortError(err)) { /* best-effort, silent */ } });
  }, [user?.id]);

  // Redirect /app?view=profile: authenticated -> /app/profile; else -> login with returnUrl
  useEffect(() => {
    if (authLoading) return;
    if (searchParams?.get('view') !== 'profile') return;
    const profileWithVoice = '/app/profile?view=profile';
    if (user) {
      router.replace(profileWithVoice);
    } else {
      router.replace(`/auth/login?returnUrl=${encodeURIComponent(profileWithVoice)}`);
    }
  }, [authLoading, searchParams, user, router]);

  if (authLoading) {
    return (
      <div className="flex h-screen layout-background items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="auth-spinner w-8 h-8" />
          <p className="text-sm text-secondary-foreground">
            Initializing...
          </p>
        </div>
      </div>
    );
  }

  return (
    // P2.3: ProfileProvider wraps the app shell so all components share one
    // profile instance. Sidebar, ChatInterface, ProfileModal, and the
    // useChat hook all read from this provider rather than fetching/storing
    // their own copy.
    <ProfileProvider enabled={!!user}>
    <AppShellProvider value={shellValue}>
    <AkiraProvider>
      <div className="flex h-screen layout-background">
        <AkiraOverlay />
        {isMobile && (
          <div
            className="fixed top-0 left-0 right-0 z-40 border-b border-landing-border md:hidden flex items-center justify-between backdrop-blur-md bg-card/85"
            style={{
              height: 'var(--landing-header-height)',
              paddingLeft: 'var(--landing-pad)',
              paddingRight: 'var(--landing-pad)',
            }}
          >
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="p-2 rounded-lg hover:bg-border-light transition-colors"
              aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
            >
              {mobileMenuOpen ? (
                <X className="w-6 h-6 text-secondary-foreground" />
              ) : (
                <Menu className="w-6 h-6 text-secondary-foreground" />
              )}
            </button>
            <Link href="/" className="no-underline inline-flex items-center" aria-label="Trajectry">
              <Image
                src="/Trajectry1.png"
                alt="Trajectry"
                width={140}
                height={48}
                priority
                className="h-10 w-auto"
              />
            </Link>
            <div className="w-10" aria-hidden />
          </div>
        )}

        {isMobile && mobileMenuOpen && (
          <div
            className="fixed inset-0 bg-black/50 z-30 md:hidden"
            onClick={() => setMobileMenuOpen(false)}
          />
        )}

        <div
          className={
            isMobile
              ? `fixed inset-y-0 left-0 z-40 transform transition-transform duration-300 ease-in-out ${mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'}`
              : ''
          }
        >
          <Sidebar
            onFileUpload={handleFileUpload}
            sessionId={sessionId}
            onNewChat={handleNewChat}
          />
        </div>

        <main
          className={`flex flex-1 flex-col min-h-0 min-w-0 overflow-hidden ${
            isMobile ? 'ml-0 pt-14' : 'ml-20'
          }`}
        >
          <PageTransition>{children}</PageTransition>
        </main>
      </div>
    </AkiraProvider>
    </AppShellProvider>
    </ProfileProvider>
  );
}

export default function AppLayoutWrapper({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<div className="min-h-screen bg-muted flex items-center justify-center"><div className="text-muted-foreground">Loading...</div></div>}>
      <AppLayout>{children}</AppLayout>
    </Suspense>
  );
}