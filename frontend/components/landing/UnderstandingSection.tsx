'use client';

import React from 'react';
import Image from 'next/image';
import { VerticalSteps } from '../ui/vertical-steps';

const POINTS = [
  {
    number: '01',
    title: 'Signals, not just keywords',
    description: "We capture the patterns behind your profile: what you're good at, what drives you, and what kind of environment helps you do your best.",
  },
  {
    number: '02',
    title: 'Structured understanding',
    description: 'Those signals are organized into a decision graph that reflects your strengths, motivations, work style, and career direction.',
  },
  {
    number: '03',
    title: 'Precision Matching',
    description: 'Instead of throwing jobs at you, Akira identifies companies that fit and shows why they fit - from culture to ownership to trajectory.',
  },
 ] as const;

export default function UnderstandingSection() {
  return (
    <section className="relative w-full !border-t-0" id="how-it-works">
      <div className="max-w-7xl mx-auto px-[20px] relative">
        <div className="flex min-h-screen flex-col md:flex-row gap-16 mb-40 md:gap-32 items-center py-24 md:py-32">

          {/* Left: Visual */}
          <div className="hidden md:flex w-1/2 items-center justify-center relative">
            <div className="relative aspect-square w-full max-w-[540px] group">
              <div className="absolute inset-4 border border-black/10 rounded-2xl rotate-3 transition-transform duration-700 group-hover:rotate-0" />
              <div className="relative h-full w-full overflow-hidden rounded-2xl shadow-[0_40px_100px_-20px_rgba(0,0,0,0.1)] bg-white border border-black/10">
                <Image
                  src="/landing/understanding-visual.png"
                  alt="AI Career Intelligence"
                  fill
                  className="object-cover transition-transform duration-700 group-hover:scale-105"
                  priority
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/20 via-transparent to-transparent" />
              </div>
            </div>
            <div className="absolute -top-10 -left-10 w-40 h-40 bg-[var(--landing-accent)]/5 rounded-full blur-3xl opacity-50" />
            <div
              className="absolute inset-0 -z-10 pointer-events-none opacity-[0.03]"
              style={{ backgroundImage: 'radial-gradient(circle at 1px 1px, black 1px, transparent 0)', backgroundSize: '32px 32px' }}
            />
          </div>

          {/* Right: Fixed points */}
          <div className="w-full md:w-1/2 flex flex-col h-full justify-center">

            {/* Header - Aligned with Section 2 */}
            <div className="mb-4 max-w-2xl pb-6 border-b border-black/5">
              <h3
                className="text-6xl md:text-8xl font-normal tracking-tight"
                style={{
                  fontFamily: 'var(--font-family-serif)',
                  color: 'var(--landing-text)',
                  lineHeight: 0.95,
                }}
              >
                We understand you before we match you.
              </h3>
            </div>

            <div className="max-w-2xl">
              <VerticalSteps steps={POINTS} connectorStyle="straight" />
            </div>
          </div>

        </div>
      </div>
    </section>
  );
}