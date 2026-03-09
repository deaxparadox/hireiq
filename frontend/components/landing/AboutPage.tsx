'use client';

import React from 'react';
import Link from 'next/link';
import LandingLayout from './LandingLayout';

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
      <main className="flex-1 min-h-0 overflow-hidden flex">
        {/* Left half: Our story block */}
        <section
          className="w-1/2 flex flex-col justify-center shrink-0 overflow-auto"
          style={{
            paddingLeft: 'var(--landing-pad)',
            paddingRight: 'var(--landing-pad)',
            maxHeight: 'calc(100vh - var(--landing-header-height) - var(--landing-footer-height))',
          }}
        >
          <div className="flex flex-col gap-4 md:gap-5 max-w-xl">
            <span
              className="inline-flex w-fit rounded-md text-xs font-semibold px-3 py-1.5"
              style={{ backgroundColor: 'var(--landing-cta-bg)', color: 'var(--landing-cta-text)' }}
            >
              Our story
            </span>
            <h1
              className="font-semibold text-2xl md:text-3xl lg:text-[2rem] leading-tight tracking-tight"
              style={{ color: 'var(--landing-text)' }}
            >
              AI speed, recommender-system accuracy.
            </h1>
            <p
              className="text-sm md:text-base leading-relaxed"
              style={{ color: 'var(--landing-text-body)' }}
            >
              We apply large-scale recommender principles to hiring. We model what makes candidates succeed and rank companies and roles by how well they fit you—so you spend time on opportunities that match, not on noise.
            </p>
            <Link
              href="/app"
              className="inline-flex w-fit rounded-full text-sm font-medium px-5 py-2.5 hover:opacity-90 transition-opacity no-underline"
              style={{ backgroundColor: 'var(--landing-cta-bg)', color: 'var(--landing-cta-text)' }}
            >
              Get started
            </Link>
          </div>
        </section>

        {/* Right half: numbered steps */}
        <section
          className="w-1/2 flex flex-col justify-center shrink-0 overflow-auto pl-8 pr-[var(--landing-pad)]"
          style={{
            maxHeight: 'calc(100vh - var(--landing-header-height) - var(--landing-footer-height))',
          }}
        >
          <div className="relative flex flex-col justify-evenly gap-6 md:gap-8">
            <div className="absolute left-0 top-2 bottom-2 w-px bg-[var(--color-border-light)]" aria-hidden />
            {ABOUT_STEPS.map((step) => (
              <div key={step.number} className="relative flex gap-4 pl-0">
                <span
                  className="text-3xl font-light tabular-nums shrink-0 w-12 text-right"
                  style={{ color: '#ccc' }}
                >
                  {step.number}
                </span>
                <div className="flex flex-col gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2
                      className="font-semibold text-base md:text-lg"
                      style={{ color: 'var(--landing-text)' }}
                    >
                      {step.title}
                    </h2>
                    <span
                      className="rounded-md text-xs font-medium px-2 py-0.5"
                      style={{ backgroundColor: 'var(--landing-step-tag-bg)', color: 'var(--landing-text)' }}
                    >
                      {step.tag}
                    </span>
                  </div>
                  <p
                    className="text-sm leading-relaxed"
                    style={{ color: 'var(--landing-text-body)' }}
                  >
                    {step.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>
    </LandingLayout>
  );
}
