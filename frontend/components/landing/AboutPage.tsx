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
      <main style={{ fontFamily: 'var(--landing-sans)', background: 'var(--landing-bg)' }}>

        {/* ── SECTION 1: Hero — Our Story ── */}
        <section
          className="flex items-center"
          style={{
            minHeight: '90vh',
            padding: '120px 0 80px',
            background: 'linear-gradient(180deg, #FAFAF8 0%, #F3F4F0 100%)',
          }}
        >
          <div
            className="grid grid-cols-1 md:grid-cols-2 gap-12 md:gap-16 items-center mx-auto"
            style={{ maxWidth: 'var(--landing-max-width)', padding: '0 var(--landing-pad)' }}
          >
            <motion.div
              initial="hidden"
              animate="visible"
              variants={fadeIn}
              transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
            >
              <div
                className="inline-flex items-center gap-2 rounded-full mb-6"
                style={{
                  padding: '6px 16px 6px 6px',
                  background: 'var(--landing-bg-card)',
                  border: '1px solid var(--landing-border)',
                  fontSize: '13px',
                  fontWeight: 500,
                  color: 'var(--landing-text-muted)',
                }}
              >
                <div
                  className="flex items-center justify-center rounded-full"
                  style={{
                    width: '24px',
                    height: '24px',
                    background: 'var(--landing-accent-light)',
                    fontSize: '9px',
                    fontWeight: 700,
                    color: 'var(--landing-accent)',
                  }}
                >
                  T
                </div>
                Our Story
              </div>
              <h1
                style={{
                  fontFamily: 'var(--landing-serif)',
                  fontSize: 'clamp(38px, 5.5vw, 64px)',
                  lineHeight: 1.08,
                  letterSpacing: '-0.025em',
                  color: 'var(--landing-text)',
                  marginBottom: '24px',
                  fontWeight: 400,
                }}
              >
                AI speed,{' '}
                <br />
                <span style={{ color: 'var(--landing-text-muted)' }}>
                  recommender-system accuracy.
                </span>
              </h1>
              <p
                style={{
                  fontSize: 'clamp(15px, 1.3vw, 18px)',
                  color: 'var(--landing-text-muted)',
                  lineHeight: 1.7,
                  maxWidth: '480px',
                }}
              >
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
        <section style={{ padding: '100px 0', background: '#F8F7F3', borderTop: '1px solid rgba(0,0,0,0.05)' }}>
          <div
            className="grid grid-cols-1 md:grid-cols-2 gap-16 md:gap-24 items-center mx-auto"
            style={{ maxWidth: 'var(--landing-max-width)', padding: '0 var(--landing-pad)' }}
          >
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
              <span
                style={{
                  fontSize: '12px',
                  fontWeight: 700,
                  textTransform: 'uppercase',
                  letterSpacing: '0.2em',
                  color: 'var(--landing-accent)',
                }}
              >
                The Trajectry Advantage
              </span>
              <h2
                style={{
                  fontFamily: 'var(--landing-serif)',
                  fontSize: 'clamp(32px, 4vw, 52px)',
                  lineHeight: 1.1,
                  letterSpacing: '-0.02em',
                  fontWeight: 400,
                  color: 'var(--landing-text)',
                  marginTop: '16px',
                  marginBottom: '20px',
                }}
              >
                Precision-engineered{' '}
                <br />
                professional growth.
              </h2>
              <p
                style={{
                  fontSize: 'clamp(15px, 1.3vw, 18px)',
                  color: 'var(--landing-text-muted)',
                  lineHeight: 1.7,
                  maxWidth: '460px',
                }}
              >
                While you focus on your current work, Trajectry builds a unique graph of your personality, skills, and values to find companies that share your DNA.
              </p>
            </motion.div>
          </div>
        </section>

        {/* ── SECTION 3: CTA ── */}
        <section
          className="text-center"
          style={{
            background: '#F4FBFF',
            padding: '100px 24px',
          }}
        >
          <motion.div
            initial="hidden"
            whileInView="visible"
            variants={fadeIn}
            transition={{ duration: 0.6 }}
            viewport={{ once: true, margin: '-80px' }}
          >
            <h2
              style={{
                fontFamily: 'var(--landing-serif)',
                fontSize: 'clamp(34px, 4.5vw, 54px)',
                lineHeight: 1.15,
                letterSpacing: '-0.02em',
                fontWeight: 400,
                marginBottom: '14px',
              }}
            >
              Ready to find your
              <br />
              right-fit companies?
            </h2>
            <p
              style={{
                fontSize: '16px',
                color: 'var(--landing-text-muted)',
                lineHeight: 1.7,
                maxWidth: '520px',
                margin: '0 auto 36px',
              }}
            >
              Join candidates who are matched to roles by fit, not by luck. Start a conversation with Akira and see what your career graph reveals.
            </p>
            <div className="flex gap-3.5 justify-center flex-wrap">
              <Link
                href="/app"
                className="inline-flex items-center justify-center gap-2 no-underline rounded-full transition-all hover:border-[#ccc] hover:bg-black/[0.02]"
                style={{
                  padding: '14px 32px',
                  background: 'transparent',
                  color: 'var(--landing-text)',
                  fontSize: '15px',
                  fontWeight: 500,
                  fontFamily: 'var(--landing-sans)',
                  border: '1px solid var(--landing-border)',
                }}
              >
                Explore Matches
              </Link>
              <Link
                href={isAuthenticated ? '/app' : '/auth/signup'}
                className="inline-flex items-center justify-center gap-2 no-underline rounded-full transition-opacity hover:opacity-85"
                style={{
                  padding: '14px 32px',
                  background: 'var(--landing-cta-bg)',
                  color: '#fff',
                  fontSize: '15px',
                  fontWeight: 500,
                  fontFamily: 'var(--landing-sans)',
                }}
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
