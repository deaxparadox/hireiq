import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function HeroSection({ isAuthenticated }: { isAuthenticated: boolean }) {
  return (
    <section className="landing-hero">
      <motion.div
        className="max-w-[800px]"
        initial="hidden"
        animate="visible"
        variants={fadeIn}
        transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
      >
        <div className="landing-pill mb-6">
          <div className="landing-pill-icon">Ak</div>
          Meet Akira, your AI job matching agent
        </div>
        <h1 className="landing-h1-hero">
          Never apply to a random job again
        </h1>
        <p className="landing-body-center mb-10">
          Trajectry is an AI agent that understands you and the labor market.
          It will target the right-fit companies and the people who can hire you.
        </p>
        <div className="flex gap-3.5 justify-center flex-wrap">
          <Link href="/app/chat" className="landing-btn-outline">
            Explore Matches
          </Link>
          <Link
            href={isAuthenticated ? '/app/matches' : '/auth/signup'}
            className="landing-btn-primary"
          >
            Personalise My Path
          </Link>
        </div>
        <div className="flex justify-center gap-10 md:gap-16 mt-14 flex-wrap">
          <div className="text-center">
            <div className="landing-stat-number">10<span>k+</span></div>
            <div className="landing-stat-label">Companies Scanned</div>
          </div>
          <div className="text-center">
            <div className="landing-stat-number">
              1<span id="seconds-symbol">s</span>
            </div>
            <div className="landing-stat-label">Latency Matching</div>
          </div>
          <div className="text-center">
            <div className="landing-stat-number">24/7</div>
            <div className="landing-stat-label">Market Vigilance</div>
          </div>
        </div>
      </motion.div>
    </section>
  );
}
