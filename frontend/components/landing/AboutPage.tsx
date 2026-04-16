'use client';

import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { useAuth } from '@/hooks/useAuth';
import LandingLayout from './LandingLayout';
import { fadeIn } from './data/landingData';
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
  const { user } = useAuth();
  const isAuthenticated = !!user;

  return (
    <LandingLayout currentPage="about">
      <main className="landing-main">

        {/* ── SECTION 1: Hero — Our Story ── */}
        <section className="about-hero">
          <div className="landing-container grid grid-cols-1 md:grid-cols-2 gap-12 md:gap-16 items-center">
            <motion.div
              initial="hidden"
              animate="visible"
              variants={fadeIn}
              transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
            >
              <div className="landing-pill mb-6">
                <div className="landing-pill-icon">T</div>
                Our Story
              </div>
              <h1 className="landing-h1">
                AI speed,{' '}
                <br />
                <span className="text-[var(--landing-text-muted)]">
                  recommender-system accuracy.
                </span>
              </h1>
              <p className="landing-body max-w-[480px]">
                We apply large-scale recommender principles to hiring. We model what makes candidates succeed and rank companies and roles by how well they fit you — so you spend time on opportunities that match, not on noise.
              </p>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.7, delay: 0.15, ease: [0.22, 1, 0.36, 1] }}
              className="flex items-center justify-center"
            >
              <div className="w-full max-w-2xl">
                <LandingAccordionItem />
              </div>
            </motion.div>
          </div>
        </section>

        {/* ── SECTION 2: The Trajectry Advantage ── */}
        <section className="about-advantage">
          <div className="landing-container grid grid-cols-1 md:grid-cols-2 gap-16 md:gap-24 items-center">
            <motion.div
              className="order-2 md:order-1 flex justify-center"
              initial="hidden"
              whileInView="visible"
              variants={fadeIn}
              transition={{ duration: 0.6 }}
              viewport={{ once: true, margin: '-80px' }}
            >
              <VerticalSteps steps={TRAJECTRY_ADVANTAGES} connectorStyle="straight" />
            </motion.div>

            <motion.div
              className="order-1 md:order-2"
              initial="hidden"
              whileInView="visible"
              variants={fadeIn}
              transition={{ duration: 0.6, delay: 0.1 }}
              viewport={{ once: true, margin: '-80px' }}
            >
              <span className="landing-eyebrow">The Trajectry Advantage</span>
              <h2 className="landing-h2 mt-4 mb-5">
                Precision-engineered{' '}
                <br />
                professional growth.
              </h2>
              <p className="landing-body max-w-[460px]">
                While you focus on your current work, Trajectry builds a unique graph of your personality, skills, and values to find companies that share your DNA.
              </p>
            </motion.div>
          </div>
        </section>

        {/* ── SECTION 3: CTA ── */}
        <section className="landing-cta-section">
          <motion.div
            initial="hidden"
            whileInView="visible"
            variants={fadeIn}
            transition={{ duration: 0.6 }}
            viewport={{ once: true, margin: '-80px' }}
          >
            <h2 className="landing-h2-lg mb-3.5">
              Ready to find your
              <br />
              right-fit companies?
            </h2>
            <p className="landing-body-center mb-9">
              Join candidates who are matched to roles by fit, not by luck. Start a conversation with Akira and see what your career graph reveals.
            </p>
            <div className="flex gap-3.5 justify-center flex-wrap">
              <Link href="/app" className="landing-btn-outline">
                Explore Matches
              </Link>
              <Link
                href={isAuthenticated ? '/app' : '/auth/signup'}
                className="landing-btn-primary"
              >
                Get Started Free
              </Link>
            </div>
          </motion.div>
        </section>

      </main>
    </LandingLayout>
  );
}
