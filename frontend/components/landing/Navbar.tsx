'use client';

import Link from 'next/link';
import { useAuth } from '@/hooks/useAuth';

export default function Navbar() {
  const { user, session, loading: authLoading } = useAuth();

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-md border-b border-gray-100">
      <div className="container mx-auto px-6 py-4">
        <div className="flex items-center justify-between">
          {/* Logo */}
          <Link
            href="/"
            className="text-2xl font-bold text-text-primary"
            style={{ fontFamily: 'var(--font-family-serif)' }}
          >
            InterestInk
          </Link>

          {/* Right side: when logged in show Explore / Account; when not, show Log in + Sign Up */}
          <div className="flex items-center gap-3">
            {!authLoading && user && session ? (
              <>
                <Link
                  href="/app"
                  className="px-5 py-2.5 text-text-secondary font-medium text-base
                           hover:text-text-primary transition-colors duration-300"
                >
                  Explore
                </Link>
                <Link
                  href="/app?view=profile"
                  className="px-6 py-2.5 bg-accent text-white rounded-lg font-semibold text-base
                           hover:bg-accent-hover transition-all duration-300 shadow-md hover:shadow-lg"
                >
                  Account
                </Link>
              </>
            ) : (
              <>
                <Link
                  href="/auth/login"
                  className="px-5 py-2.5 text-text-secondary font-medium text-base
                           hover:text-text-primary transition-colors duration-300"
                >
                  Log in
                </Link>
                <Link
                  href="/auth/signup"
                  className="px-6 py-2.5 bg-accent text-white rounded-lg font-semibold text-base
                           hover:bg-accent-hover transition-all duration-300 shadow-md hover:shadow-lg"
                >
                  Sign Up
                </Link>
              </>
            )}
          </div>
        </div>
      </div>
    </nav>
  );
}
