'use client';

import Link from 'next/link';

export default function Navbar() {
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

          {/* Middle Navigation - JobSeekers, Companies, Recruiters */}
          <div className="hidden md:flex items-center gap-8">
            <a
              href="#jobseekers"
              className="text-base font-medium text-text-secondary hover:text-accent transition-colors duration-300"
            >
              JobSeekers
            </a>
            <a
              href="#companies"
              className="text-base font-medium text-text-secondary hover:text-accent transition-colors duration-300"
            >
              Companies
            </a>
            <a
              href="#recruiters"
              className="text-base font-medium text-text-secondary hover:text-accent transition-colors duration-300"
            >
              Recruiters
            </a>
          </div>

          {/* Right Side - Signup Button */}
          <div className="flex items-center gap-4">
            <Link
              href="/auth/signup"
              className="px-6 py-2.5 bg-accent text-white rounded-lg font-semibold text-base
                       hover:bg-accent-hover transition-all duration-300 shadow-md hover:shadow-lg"
            >
              Sign Up
            </Link>
          </div>
        </div>

        {/* Mobile Menu - Optional for responsive design */}
        <div className="md:hidden mt-4 flex flex-col gap-3">
          <a
            href="#jobseekers"
            className="text-base font-medium text-text-secondary hover:text-accent transition-colors duration-300"
          >
            JobSeekers
          </a>
          <a
            href="#companies"
            className="text-base font-medium text-text-secondary hover:text-accent transition-colors duration-300"
          >
            Companies
          </a>
          <a
            href="#recruiters"
            className="text-base font-medium text-text-secondary hover:text-accent transition-colors duration-300"
          >
            Recruiters
          </a>
        </div>
      </div>
    </nav>
  );
}
