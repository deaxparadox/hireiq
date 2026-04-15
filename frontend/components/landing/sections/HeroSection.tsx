import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function HeroSection({ isAuthenticated }: { isAuthenticated: boolean }) {
  return (
    <section
      className="min-h-screen flex items-center justify-center text-center"
      style={{
        padding: '120px 24px 80px',
        background: 'linear-gradient(180deg, #FAFAF8 0%, #F3F4F0 100%)',
      }}
    >
      <motion.div
        className="max-w-[800px]"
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
            Ak
          </div>
          Meet Akira, your AI job matching agent
        </div>
        <h1
          style={{
            fontFamily: 'var(--landing-serif)',
            fontSize: 'clamp(48px, 7vw, 82px)',
            lineHeight: 1.08,
            letterSpacing: '-0.025em',
            color: 'var(--landing-text)',
            marginBottom: '28px',
            fontWeight: 400,
          }}
        >
          Never apply to a random job again
        </h1>
        <p
          style={{
            fontSize: 'clamp(16px, 1.4vw, 19px)',
            color: 'var(--landing-text-muted)',
            lineHeight: 1.65,
            maxWidth: '580px',
            margin: '0 auto 44px',
          }}
        >
          Trajectry is an AI agent that understands you and the labor market.
          It will target the right-fit companies and the people who can hire you.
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
            Personalise My Path
          </Link>
        </div>
        <div className="flex justify-center gap-10 md:gap-16 mt-14 flex-wrap">
          <div className="text-center">
            <div style={{ fontFamily: 'var(--landing-serif)', fontSize: '40px', fontWeight: 400, letterSpacing: '-0.02em' }}>10<span style={{ fontSize: '24px' }}>k+</span></div>
            <div style={{ fontSize: '12px', textTransform: 'uppercase', letterSpacing: '0.12em', color: 'var(--landing-text-tertiary)', fontWeight: 600 }}>Companies Scanned</div>
          </div>
          <div className="text-center">
            <div style={{ fontFamily: 'var(--landing-serif)', fontSize: '40px', fontWeight: 400, letterSpacing: '-0.02em' }}>1<span style={{ fontSize: '24px' }}>s</span></div>
            <div style={{ fontSize: '12px', textTransform: 'uppercase', letterSpacing: '0.12em', color: 'var(--landing-text-tertiary)', fontWeight: 600 }}>Latency Matching</div>
          </div>
          <div className="text-center">
            <div style={{ fontFamily: 'var(--landing-serif)', fontSize: '40px', fontWeight: 400, letterSpacing: '-0.02em' }}>24/7</div>
            <div style={{ fontSize: '12px', textTransform: 'uppercase', letterSpacing: '0.12em', color: 'var(--landing-text-tertiary)', fontWeight: 600 }}>Market Vigilance</div>
          </div>
        </div>
      </motion.div>
    </section>
  );
}
