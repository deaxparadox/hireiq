'use client';

import React from 'react';
import Link from 'next/link';
import Image from 'next/image';
import LandingLayout from './LandingLayout';
import { LandingAccordionItem } from '../ui/interactive-image-accordion';
import { VerticalSteps } from '../ui/vertical-steps';

const TRAJECTRY_ADVANTAGES = [
  {
    number: '01',
    title: 'High-Fidelity Match',
    tag: 'Real-time',
    description: "We map your skills, values, and ambitions to build a high-dimensional career portfolio that highlights your true value.",
  },
  {
    number: '02',
    title: 'Market Intelligence',
    tag: 'Always-on',
    description: "Akira scans thousands of roles hourly to find the 1% that truly fit your personal and professional growth goals.",
  },
  {
    number: '03',
    title: 'Strategic Narrative',
    tag: 'Ongoing',
    description: "Stay ahead with continuous market monitoring and persistent support from your personally trained AI strategist.",
  },
] as const;

export default function AboutPage() {
  return (
    <LandingLayout currentPage="about">
      <main className="flex-1 overflow-y-auto overflow-x-hidden selection:bg-[var(--landing-accent)]/30" style={{ backgroundColor: 'var(--landing-bg)' }}>
        
        {/* SECTION 1: Current Story */}
        <div className="container mx-auto px-4 min-h-[90vh] flex flex-col md:flex-row items-center gap-12 py-16">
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
            </div>
          </section>

          {/* Right Side: Interactive Image Accordion */}
          <section className="w-full md:w-1/2 flex items-center justify-center">
            <div className="w-full max-w-2xl">
              <LandingAccordionItem />
            </div>
          </section>
        </div>

        {/* SECTION 2: Flipped Layout (Steps Left, Content Right) */}
        <section className="bg-[#F8F7F3] border-t border-black/5 py-24 md:py-32">
          <div className="container mx-auto px-4 flex flex-col-reverse md:flex-row items-center gap-16 md:gap-32">
            
            {/* Left Side: Vertical Steps (Mirrored layout) */}
            <div className="w-full md:w-1/2 flex justify-center md:justify-end">
              <VerticalSteps steps={TRAJECTRY_ADVANTAGES} connectorStyle="straight" />
            </div>

            {/* Right Side: Advantage Content */}
            <div className="w-full md:w-1/2 flex flex-col gap-6">
               <div className="flex flex-col gap-5 max-w-xl">
                  <span className="text-[12px] font-bold uppercase tracking-[0.2em] text-[var(--landing-accent)]">
                    The Trajectry Advantage
                  </span>
                  <h2 
                    className="text-4xl md:text-6xl font-normal leading-[0.95]" 
                    style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)' }}
                  >
                    Precision-engineered <br/>professional growth.
                  </h2>
                  <p className="text-xl text-[var(--landing-text-muted)] font-normal leading-relaxed">
                    While you focus on your current work, Trajectry builds a unique graph of your personality, skills, and values to find companies that share your DNA.
                  </p>
               </div>
            </div>

          </div>
        </section>
      </main>
    </LandingLayout>
  );
}
