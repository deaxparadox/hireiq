'use client';

import Link from 'next/link';
import { ArrowRight, UserCircle } from 'lucide-react';
import MockUIVisual from './MockUIVisual';

// Personalize requires login: send users to app with view=profile; app will redirect to login if not authenticated
const PERSONALIZE_URL = '/app?view=profile';

export default function HeroSection() {
  return (
    <section className="relative min-h-screen flex items-center overflow-hidden bg-blue-200/20">
      <div className="absolute top-0 left-0 w-[100vw] h-[60vh] max-w-[800px] max-h-[600px] bg-blue-800/60 rounded-full blur-[120px] pointer-events-none -translate-x-1/4 -translate-y-1/4" aria-hidden />
      <div className="absolute bottom-0 right-0 w-[100vw] h-[50vh] max-w-[700px] max-h-[500px] bg-blue-800/60 rounded-full blur-[100px] pointer-events-none translate-x-1/4 translate-y-1/4" aria-hidden />
      <div className="absolute top-0 right-0 w-[18vw] h-[50vh] max-w-[700px] max-h-[400px] bg-blue-800/60 rounded-full blur-[100px] pointer-events-none -translate-x-1/4 -translate-y-1/4" aria-hidden />

      <div className="container relative z-10 mx-auto px-6 py-20 lg:py-34">
        <div className="grid lg:grid-cols-2 gap-16 lg:gap-20 items-center">
          {/* Left: Copy + CTAs */}
          <div className="animate-fade-in-up">
            <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-blue-800/60 border border-accent/20 mb-10 bg-gradient-to-r from-blue-550 to-blue-800">
              <span className="w-2 h-2 rounded-full bg-green-300 animate-pulse"></span>
              <span className="text-sm font-bold text-white">Free while in beta</span>
            </div>

            <h1
              className="text-5xl md:text-7xl lg:text-8xl font-bold text-text-primary tracking-tight"
              style={{ fontFamily: 'var(--font-serif), Georgia, serif', lineHeight: '0.95' }}
            >
              Land the job you actually want
            </h1>

            <p className="text-xl md:text-2xl text-text-secondary leading-relaxed mt-6">
              Stop applying, Start closing.
            </p>

            <div className="flex flex-col sm:flex-row gap-4 mt-12">
              <Link
                href="/app"
                className="inline-flex items-center justify-center gap-2 px-10 py-2.5
                         bg-accent text-white rounded-xl font-semibold text-lg
                         hover:bg-accent-hover hover:scale-[1.02] hover:shadow-2xl
                         transition-all duration-300 shadow-lg"
              >
                Explore <ArrowRight className="w-5 h-5" />
              </Link>

              <Link
                href={PERSONALIZE_URL}
                className="inline-flex items-center justify-center gap-2 px-10 py-2.5
                         bg-white text-text-primary rounded-xl font-semibold text-lg
                         border-2 border-gray-200 hover:border-accent/30
                         hover:scale-[1.02] hover:shadow-lg
                         transition-all duration-300"
              >
                <UserCircle className="w-5 h-5" />
                Personalize
              </Link>
            </div>

            <div className="flex items-center gap-6 text-sm text-text-secondary mt-8">
              <div className="flex items-center gap-2">
                <svg className="w-5 h-5 text-accent" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                </svg>
                <span>No credit card required</span>
              </div>
              <div className="flex items-center gap-2">
                <svg className="w-5 h-5 text-accent" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                </svg>
                <span>Setup in 2 minutes</span>
              </div>
            </div>
          </div>

          {/* Right: Visual Mockup — hidden on mobile, perspective container on desktop */}
          <div className="hidden lg:block" style={{ perspective: '1200px' }}>
            <MockUIVisual />
          </div>
        </div>
      </div>
    </section>
  );
}
