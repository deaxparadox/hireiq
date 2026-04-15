import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function HowItWorksIntro() {
  return (
    <div className="text-center" id="how" style={{ padding: '100px 24px 60px' }}>
      <motion.div
        initial="hidden"
        whileInView="visible"
        variants={fadeIn}
        transition={{ duration: 0.6 }}
        viewport={{ once: true, margin: '-80px' }}
      >
        <span
          className="inline-block rounded-full mb-7"
          style={{
            fontSize: '13px',
            fontWeight: 500,
            color: 'var(--landing-text-muted)',
            border: '1px solid var(--landing-border)',
            padding: '6px 18px',
          }}
        >
          How it works
        </span>
        <h2
          style={{
            fontFamily: 'var(--landing-serif)',
            fontSize: 'clamp(34px, 4.5vw, 54px)',
            lineHeight: 1.15,
            letterSpacing: '-0.02em',
            fontWeight: 400,
            marginBottom: '18px',
          }}
        >
          The easiest way to launch<br />your next move
        </h2>
        <p
          style={{
            fontSize: '16px',
            color: 'var(--landing-text-muted)',
            lineHeight: 1.7,
            maxWidth: '520px',
            margin: '0 auto',
          }}
        >
          Upload your profile, let Akira read your signals, and get matched to companies that actually fit — all in one platform.
        </p>
      </motion.div>
    </div>
  );
}
