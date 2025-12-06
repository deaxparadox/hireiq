'use client';

import Link from 'next/link';
import { ArrowRight, Play } from 'lucide-react';
import MockUIVisual from './MockUIVisual';

export default function HeroSection() {
  return (
    <section className="min-h-screen flex items-center bg-background">
      <div className="container mx-auto px-6 py-20">
        <div className="grid lg:grid-cols-2 gap-12 items-center">
          {/* Left: Copy + CTAs */}
          <div className="space-y-8 animate-fade-in-up">
            <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-accent/10 border border-accent/20">
              <span className="w-2 h-2 rounded-full bg-accent animate-pulse"></span>
              <span className="text-sm font-medium text-accent">Free while in beta</span>
            </div>

            <h1 className="text-5xl md:text-7xl font-bold text-text-primary leading-tight">
              Stop Spraying Resumes. Find Your Next Role with AI Precision.
            </h1>

            <p className="text-xl md:text-2xl text-text-secondary leading-relaxed">
              Get a personalized, ranked list of companies, recruiters, and events—all in one AI-powered workspace. No more scattered job boards.
            </p>

            <div className="flex flex-col sm:flex-row gap-4">
              <Link
                href="/auth/signup"
                className="inline-flex items-center justify-center gap-2 px-8 py-4
                         bg-accent text-white rounded-lg font-semibold text-lg
                         hover:bg-accent-hover transition-all duration-300
                         shadow-lg hover:shadow-xl animate-pop-in"
              >
                Start Free <ArrowRight className="w-5 h-5" />
              </Link>

              <a
                href="#demo"
                className="inline-flex items-center justify-center gap-2 px-8 py-4
                         bg-white text-text-primary rounded-lg font-semibold text-lg
                         border-2 border-gray-200 hover:border-accent/30
                         transition-all duration-300 hover:shadow-md"
              >
                <Play className="w-5 h-5" />
                Watch Demo
              </a>
            </div>

            <div className="flex items-center gap-6 text-sm text-text-secondary pt-4">
              <div className="flex items-center gap-2">
                <svg className="w-5 h-5 text-emerald-500" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                </svg>
                <span>No credit card required</span>
              </div>
              <div className="flex items-center gap-2">
                <svg className="w-5 h-5 text-emerald-500" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                </svg>
                <span>Setup in 2 minutes</span>
              </div>
            </div>
          </div>

          {/* Right: Visual Mockup */}
          <div className="animate-fade-in-up delay-100">
            <MockUIVisual />
          </div>
        </div>
      </div>
    </section>
  );
}
