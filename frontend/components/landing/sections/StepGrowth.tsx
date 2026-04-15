import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function StepGrowth() {
  return (
    <motion.div
      className="text-center"
      style={{ padding: '80px 24px' }}
      initial="hidden"
      whileInView="visible"
      variants={fadeIn}
      transition={{ duration: 0.6 }}
      viewport={{ once: true, margin: '-80px' }}
    >
      <h3
        style={{
          fontFamily: 'var(--landing-serif)',
          fontSize: 'clamp(28px, 3.2vw, 40px)',
          fontWeight: 400,
          fontVariantNumeric: 'lining-nums',
          marginBottom: '14px',
        }}
      >
        4. From First Look to Signed Offer
      </h3>
      <p
        style={{
          fontSize: '16px',
          color: 'var(--landing-text-muted)',
          lineHeight: 1.7,
          maxWidth: '520px',
          margin: '0 auto 32px',
        }}
      >
        Trajectry isn&apos;t just about discovery. It&apos;s a full-lifecycle tool to track your target companies, manage outreach, and log interview progress.
      </p>
      <Link
        href="/app"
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
        Start your journey
      </Link>
    </motion.div>
  );
}
