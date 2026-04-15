'use client';

import React, { Suspense, useEffect } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import Lenis from 'lenis';
import UpdatePasswordModal from '@/components/auth/UpdatePasswordModal';

export type LandingCurrentPage = 'home' | 'about';

interface LandingLayoutProps {
  children: React.ReactNode;
  currentPage?: LandingCurrentPage;
}

function LandingLayout({ children, currentPage = 'home' }: LandingLayoutProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const [isUpdatePasswordOpen, setIsUpdatePasswordOpen] = React.useState(false);
  const [scrolled, setScrolled] = React.useState(false);

  useEffect(() => {
    const authAction = searchParams?.get('auth');
    if (authAction === 'update-password') {
      setIsUpdatePasswordOpen(true);
    }
  }, [searchParams]);

  useEffect(() => {
    const handleScroll = () => setScrolled(window.scrollY > 10);
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  useEffect(() => {
    const lenis = new Lenis({
      duration: 1.2,
      easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
      orientation: 'vertical',
      gestureOrientation: 'vertical',
      smoothWheel: true,
      wheelMultiplier: 1,
      touchMultiplier: 2,
      infinite: false,
    });

    function raf(time: number) {
      lenis.raf(time);
      requestAnimationFrame(raf);
    }

    requestAnimationFrame(raf);

    return () => {
      lenis.destroy();
    };
  }, []);

  const handlePasswordResetSuccess = () => {
    router.push('/auth/login');
  };

  return (
    <div
      className="w-full flex flex-col"
      style={{
        minHeight: '100vh',
        backgroundColor: 'var(--landing-bg)',
        fontFamily: 'var(--landing-sans)',
      }}
    >
      {/* Header */}
      <header
        className={`fixed top-0 left-0 right-0 z-50 backdrop-blur-[12px] transition-shadow duration-300 ${scrolled ? 'shadow-[0_1px_20px_rgba(0,0,0,0.06)]' : ''}`}
        style={{
          background: 'rgba(250, 250, 248, 0.9)',
          borderBottom: '1px solid var(--landing-border)',
        }}
      >
        <div
          className="flex items-center justify-between mx-auto"
          style={{
            maxWidth: 'var(--landing-max-width)',
            padding: '0 var(--landing-pad)',
            height: 'var(--landing-header-height)',
          }}
        >
          <Link
            href="/"
            className="no-underline"
            style={{
              fontFamily: 'var(--landing-serif)',
              fontSize: '20px',
              fontStyle: 'italic',
              fontWeight: 600,
              color: 'var(--landing-text)',
              letterSpacing: '-0.01em',
            }}
          >
            Trajectry
          </Link>

          <nav className="flex items-center gap-8">
            <Link
              href="#how"
              className="hidden md:inline text-[14px] no-underline transition-colors hover:text-[var(--landing-text)]"
              style={{ color: 'var(--landing-text-muted)' }}
            >
              How it works
            </Link>
            <Link
              href="#faq"
              className="hidden md:inline text-[14px] no-underline transition-colors hover:text-[var(--landing-text)]"
              style={{ color: 'var(--landing-text-muted)' }}
            >
              FAQ
            </Link>
            {!user && (
              <Link
                href="/auth/login"
                className="text-[14px] font-medium no-underline"
                style={{ color: 'var(--landing-text)' }}
              >
                Login
              </Link>
            )}
            <Link
              href={user ? '/app' : '/auth/signup'}
              className="text-[13px] font-medium no-underline rounded-full transition-opacity hover:opacity-85"
              style={{
                background: 'var(--landing-cta-bg)',
                color: '#fff',
                padding: '8px 20px',
              }}
            >
              {user ? 'Go to app' : 'Sign up'}
            </Link>
          </nav>
        </div>
      </header>

      {children}

      {/* Footer */}
      <footer
        style={{
          borderTop: '1px solid var(--landing-border)',
          padding: '32px 0 24px',
          backgroundColor: 'var(--landing-bg)',
        }}
      >
        <div
          className="flex flex-col sm:flex-row items-center justify-between gap-4 mx-auto"
          style={{
            maxWidth: 'var(--landing-max-width)',
            padding: '0 var(--landing-pad)',
          }}
        >
          <div className="flex items-center gap-6 flex-wrap justify-center">
            <nav className="flex items-center gap-5">
              <Link href="/about" className="text-[13px] no-underline hover:text-[var(--landing-text)]" style={{ color: 'var(--landing-text-muted)' }}>About</Link>
              <Link href="/careers" className="text-[13px] no-underline hover:text-[var(--landing-text)]" style={{ color: 'var(--landing-text-muted)' }}>Careers</Link>
              <Link href="/press" className="text-[13px] no-underline hover:text-[var(--landing-text)]" style={{ color: 'var(--landing-text-muted)' }}>Press</Link>
              <Link href="/blog" className="text-[13px] no-underline hover:text-[var(--landing-text)]" style={{ color: 'var(--landing-text-muted)' }}>Blog</Link>
              <Link href="/security" className="text-[13px] no-underline hover:text-[var(--landing-text)]" style={{ color: 'var(--landing-text-muted)' }}>Security</Link>
              <Link href="/terms" className="text-[13px] no-underline hover:text-[var(--landing-text)]" style={{ color: 'var(--landing-text-muted)' }}>Terms</Link>
              <Link href="/privacy" className="text-[13px] no-underline hover:text-[var(--landing-text)]" style={{ color: 'var(--landing-text-muted)' }}>Privacy</Link>
            </nav>
          </div>

          <div className="flex items-center gap-5">
            <div className="flex items-center gap-3">
              <a href="https://linkedin.com" target="_blank" rel="noopener noreferrer" aria-label="LinkedIn" className="footer-social">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 01-2.063-2.065 2.064 2.064 0 112.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg>
              </a>
              <a href="https://x.com" target="_blank" rel="noopener noreferrer" aria-label="X" className="footer-social">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>
              </a>
              <a href="https://instagram.com" target="_blank" rel="noopener noreferrer" aria-label="Instagram" className="footer-social">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zM12 0C8.741 0 8.333.014 7.053.072 2.695.272.273 2.69.073 7.052.014 8.333 0 8.741 0 12c0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98C8.333 23.986 8.741 24 12 24c3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98C15.668.014 15.259 0 12 0zm0 5.838a6.162 6.162 0 100 12.324 6.162 6.162 0 000-12.324zM12 16a4 4 0 110-8 4 4 0 010 8zm6.406-11.845a1.44 1.44 0 100 2.881 1.44 1.44 0 000-2.881z"/></svg>
              </a>
            </div>
            <span className="text-[12px]" style={{ color: 'var(--landing-text-tertiary)' }}>
              &copy; 2026 Trajectry. All rights reserved.
            </span>
          </div>
        </div>
      </footer>

      <UpdatePasswordModal
        isOpen={isUpdatePasswordOpen}
        onClose={() => setIsUpdatePasswordOpen(false)}
        onSuccess={handlePasswordResetSuccess}
      />
    </div>
  );
}

export default function LandingLayoutWrapper({ children, currentPage }: LandingLayoutProps) {
  return (
    <Suspense fallback={<div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--landing-bg)' }}><div style={{ color: 'var(--landing-text-muted)' }}>Loading...</div></div>}>
      <LandingLayout currentPage={currentPage}>{children}</LandingLayout>
    </Suspense>
  );
}
