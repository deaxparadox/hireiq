'use client';

import React, { Suspense } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useSearchParams, useRouter } from 'next/navigation';
import LoginModal from '@/components/auth/LoginModal';
import SignupModal from '@/components/auth/SignupModal';
import ForgotPasswordModal from '@/components/auth/ForgotPasswordModal';
import UpdatePasswordModal from '@/components/auth/UpdatePasswordModal';
import { useAuth } from '@/hooks/useAuth';

export type LandingCurrentPage = 'home' | 'about';

interface LandingLayoutProps {
  children: React.ReactNode;
  currentPage?: LandingCurrentPage;
}

function LandingLayout({ children, currentPage = 'home' }: LandingLayoutProps) {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { user } = useAuth();
  const authMode = searchParams.get('auth'); // 'login' | 'signup'
  const returnUrl = searchParams.get('returnUrl') || '/app';

  const closeAuthModal = () => router.push('/');
  const openLogin = () => router.push(returnUrl !== '/app' ? `/?auth=login&returnUrl=${encodeURIComponent(returnUrl)}` : '/?auth=login');
  const openSignup = () => router.push(returnUrl !== '/app' ? `/?auth=signup&returnUrl=${encodeURIComponent(returnUrl)}` : '/?auth=signup');
  const openForgotPassword = () => router.push(returnUrl !== '/app' ? `/?auth=forgot-password&returnUrl=${encodeURIComponent(returnUrl)}` : '/?auth=forgot-password');

  const handlePasswordResetSuccess = () => {
    // Redirect to login after successful password update
    router.push('/?auth=login');
  };

  return (
    <div
      className="w-full flex flex-col"
      style={{
        minHeight: '100vh',
        backgroundColor: 'var(--landing-bg)',
      }}
    >
      <header
        className="sticky top-0 z-50 border-b flex items-center justify-between backdrop-blur-md"
        style={{
          height: 'var(--landing-header-height)',
          backgroundColor: 'rgba(255, 255, 255, 0.85)',
          borderColor: 'var(--landing-border)',
          paddingLeft: 'var(--landing-pad)',
          paddingRight: 'var(--landing-pad)',
        }}
      >
        <Link
          href="/"
          className="no-underline inline-flex items-center"
          aria-label="Trajectry"
        >
          <Image
            src="/Trajectry.png"
            alt="Trajectry"
            width={140}
            height={48}
            priority
            className="h-12 w-auto"
          />
        </Link>

        <div className="hidden md:flex items-center" style={{ gap: '28px' }}>
          {currentPage === 'about' ? (
            <span className="text-[14px] leading-none font-medium" style={{ color: 'var(--landing-text)' }}>
              Our story
            </span>
          ) : (
            <Link href="/about" className="text-[14px] no-underline leading-none font-medium" style={{ color: 'var(--landing-text)' }}>
              Our story
            </Link>
          )}
          {!user ? (
            <>
              <Link href="/?auth=login" className="text-[14px] no-underline leading-none font-medium" style={{ color: 'var(--landing-text)' }}>
                Sign in
              </Link>
              <Link
                href="/app"
                className="px-[18px] py-[9px] rounded-full text-[14px] font-medium no-underline whitespace-nowrap"
                style={{
                  backgroundColor: 'var(--landing-accent)',
                  color: 'var(--landing-cta-text)',
                  boxShadow: '0 10px 24px rgba(37, 137, 201, 0.18)',
                }}
              >
                Get started
              </Link>
            </>
          ) : (
            <Link
              href="/app"
              className="px-[18px] py-[9px] rounded-full text-[14px] font-medium no-underline whitespace-nowrap"
              style={{
                backgroundColor: 'var(--landing-accent)',
                color: 'var(--landing-cta-text)',
                boxShadow: '0 10px 24px rgba(37, 137, 201, 0.18)',
              }}
            >
              Go to app
            </Link>
          )}
        </div>

        <div className="flex md:hidden items-center">
          <Link
            href="/app"
            className="px-4 py-2 rounded-full text-[14px] font-medium no-underline"
            style={{
              backgroundColor: 'var(--landing-accent)',
              color: 'var(--landing-cta-text)',
              boxShadow: '0 10px 24px rgba(37, 137, 201, 0.18)',
            }}
          >
            {user ? 'Go to app' : 'Get started'}
          </Link>
        </div>
      </header>

      {children}

      <LoginModal
        isOpen={authMode === 'login'}
        onClose={closeAuthModal}
        returnUrl={returnUrl}
        onSwitchToSignup={openSignup}
        onSwitchToForgotPassword={openForgotPassword}
      />
      <SignupModal
        isOpen={authMode === 'signup'}
        onClose={closeAuthModal}
        returnUrl={returnUrl}
        onSwitchToLogin={openLogin}
      />
      <ForgotPasswordModal
        isOpen={authMode === 'forgot-password'}
        onClose={closeAuthModal}
        onBackToLogin={openLogin}
      />
      <UpdatePasswordModal
        isOpen={authMode === 'update-password'}
        onClose={closeAuthModal}
        onSuccess={handlePasswordResetSuccess}
      />

      <footer
        className="landing-footer-bg shrink-0 min-[900px]:bg-transparent min-[900px]:border-t"
        style={{
          height: 'var(--landing-footer-height)',
          borderColor: 'var(--landing-border)',
        }}
      >
        <div
          className="hidden min-[900px]:flex w-full h-full flex-wrap items-center justify-center gap-x-3.5 text-[13px] font-normal"
          style={{
            paddingLeft: '12%',
            paddingRight: '22%',
            color: 'var(--landing-footer-text)',
            backgroundColor: 'transparent',
          }}
        >
          <Link href="#help" className="no-underline text-inherit hover:text-white transition-colors">Help</Link>
          <span className="opacity-30">·</span>
          <Link href="#status" className="no-underline text-inherit hover:text-white transition-colors">Status</Link>
          <span className="opacity-30">·</span>
          <Link href="/about" className="no-underline text-inherit hover:text-white transition-colors">About</Link>
          <span className="opacity-30">·</span>
          <Link href="#careers" className="no-underline text-inherit hover:text-white transition-colors">Careers</Link>
          <span className="opacity-30">·</span>
          <Link href="#press" className="no-underline text-inherit hover:text-white transition-colors">Press</Link>
          <span className="opacity-30">·</span>
          <Link href="#blog" className="no-underline text-inherit hover:text-white transition-colors">Blog</Link>
          <span className="opacity-30">·</span>
          <Link href="#privacy" className="no-underline text-inherit hover:text-white transition-colors">Privacy</Link>
          <span className="opacity-30">·</span>
          <Link href="#rules" className="no-underline text-inherit hover:text-white transition-colors">Rules</Link>
          <span className="opacity-30">·</span>
          <Link href="#terms" className="no-underline text-inherit hover:text-white transition-colors">Terms</Link>
          <span className="opacity-30">·</span>
          <Link href="#tts" className="no-underline text-inherit hover:text-white transition-colors">Text to speech</Link>
        </div>
        <div
          className="flex min-[900px]:hidden w-full h-full items-center justify-end gap-x-3.5 text-[13px] font-normal"
          style={{
            paddingLeft: '12%',
            paddingRight: '22%',
            color: 'var(--landing-footer-text)',
          }}
        >
          <Link href="/about" className="no-underline text-inherit hover:text-white transition-colors">About</Link>
          <span className="opacity-30">·</span>
          <Link href="#help" className="no-underline text-inherit hover:text-white transition-colors">Help</Link>
          <span className="opacity-30">·</span>
          <Link href="#terms" className="no-underline text-inherit hover:text-white transition-colors">Terms</Link>
          <span className="opacity-30">·</span>
          <Link href="#privacy" className="no-underline text-inherit hover:text-white transition-colors">Privacy</Link>
        </div>
      </footer>
    </div>
  );
}

export default function LandingLayoutWrapper({ children, currentPage }: LandingLayoutProps) {
  return (
    <Suspense fallback={<div className="min-h-screen bg-gray-50 flex items-center justify-center"><div className="text-gray-500">Loading...</div></div>}>
      <LandingLayout currentPage={currentPage}>{children}</LandingLayout>
    </Suspense>
  );
}