'use client';

import React from 'react';
import Link from 'next/link';
import Image from 'next/image';
import LandingLayout from './LandingLayout';
import { LandingAccordionItem } from '../ui/interactive-image-accordion';

const ABOUT_STEPS = [
  {
    number: '01',
    title: 'Define your profile',
    tag: 'Skills & goals',
    description: "Tell us your experience, skills, and preferences. We normalise to industries and roles so every search is precise.",
  },
  {
    number: '02',
    title: 'Search in plain English',
    tag: 'Natural language',
    description: "Ask for companies, roles, or industries. Our AI finds matches and ranks them by how well they fit you.",
  },
  {
    number: '03',
    title: 'Get actionable results',
    tag: 'Ongoing',
    description: "See companies and roles with fit scores. Refine with filters, save favourites, and use the same system for portfolios and career moves.",
  },
] as const;

export default function AboutPage() {
  return (
    <LandingLayout currentPage="about">
      <main className="flex-1 min-h-0 overflow-auto md:overflow-hidden">
        <div className="container mx-auto px-4 h-full flex flex-col md:flex-row items-center gap-12 py-12 md:py-0">
          
          {/* Left Side: Our Story Content */}
          <section className="w-full md:w-1/2 flex flex-col justify-center gap-6">
            <div className="flex flex-col gap-5 max-w-xl">
              <span
                className="inline-flex w-fit rounded-xl text-[10px] uppercase tracking-widest font-bold px-4 py-1.5"
                style={{ backgroundColor: 'var(--landing-cta-bg)', color: 'var(--landing-cta-text)' }}
              >
                Our Story
              </span>
              <h1
                className="font-bold text-4xl md:text-5xl lg:text-6xl leading-[1.1] tracking-tighter"
                style={{ color: 'var(--landing-text)' }}
              >
                AI speed, <br />
                <span className="opacity-50 text-[0.8em]">recommender-system accuracy.</span>
              </h1>
              <p
                className="text-base md:text-lg leading-relaxed max-w-lg"
                style={{ color: 'var(--landing-text-body)' }}
              >
                We apply large-scale recommender principles to hiring. We model what makes candidates succeed and rank companies and roles by how well they fit you—so you spend time on opportunities that match, not on noise.
              </p>
              
              <div className="flex items-center gap-4 mt-4">
                <Link
                  href="/app"
                  className="inline-flex items-center justify-center rounded-xl text-base font-bold px-[18px] py-[9px] hover:opacity-90 transition-all shadow-lg hover:shadow-xl active:scale-95 no-underline"
                  style={{ backgroundColor: 'var(--landing-cta-bg)', color: 'var(--landing-cta-text)' }}
                >
                  Start your journey
                </Link>
                <Link
                  href="/app?view=profile"
                  className="inline-flex items-center justify-center rounded-xl text-[#000000] font-bold px-[18px] py-[9px] hover:opacity-90 transition-all shadow-lg hover:shadow-xl active:scale-95 no-underline"
                  style={{color: 'var(--landing-text)' }}
                >
                  Meet Akira
                </Link>
              </div>
            </div>
          </section>

          {/* Right Side: Interactive Image Accordion */}
          <section className="w-full md:w-1/2 flex items-center justify-center">
            <div className="w-full max-w-2xl">
              <LandingAccordionItem />
            </div>
          </section>
        </div>
      </main>
    </LandingLayout>
  );
}
