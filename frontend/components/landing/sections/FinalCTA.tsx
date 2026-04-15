import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function FinalCTA({ isAuthenticated }: { isAuthenticated: boolean }) {
  return (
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
          Precision-engineered<br />professional growth.
        </h2>
        <p
          style={{
            fontSize: '16px',
            color: 'var(--landing-text-muted)',
            lineHeight: 1.7,
            maxWidth: '520px',
            margin: '0 auto 28px',
          }}
        >
          Stay ahead with continuous market monitoring and persistent support from your personally trained AI strategist.
        </p>
        <div className="flex justify-center gap-6 mb-9 flex-wrap">
          <div className="stat-card">
            <h3>97%</h3>
            <span>match accuracy</span>
          </div>
          <div className="stat-card">
            <h3>5&times;</h3>
            <span>faster offers</span>
          </div>
        </div>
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
          Get started
        </Link>
      </motion.div>
    </section>
  );
}
