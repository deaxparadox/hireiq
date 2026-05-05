import React from 'react';
import Image from 'next/image';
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
          <div className="landing-pill-icon">
            <Image
              src="/akira.png"
              alt=""
              width={24}
              height={24}
              className="landing-pill-logo"
            />
          </div>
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
        <div className="flex flex-wrap justify-center gap-10 md:gap-16 mt-14">
          <div className="flex min-w-[7.5rem] max-w-[12rem] flex-1 flex-col items-center text-center sm:min-w-0 sm:max-w-none sm:flex-none sm:basis-[10.5rem]">
            <div className="landing-stat-number">10<span>k+</span></div>
            <div className="landing-stat-label">Companies Scanned</div>
          </div>
          <div className="flex min-w-[7.5rem] max-w-[12rem] flex-1 flex-col items-center text-center sm:min-w-0 sm:max-w-none sm:flex-none sm:basis-[10.5rem]">
            <div className="landing-stat-number">
              1<span id="seconds-symbol">s</span>
            </div>
            <div className="landing-stat-label">Latency Matching</div>
          </div>
          <div className="flex min-w-[7.5rem] max-w-[12rem] flex-1 flex-col items-center text-center sm:min-w-0 sm:max-w-none sm:flex-none sm:basis-[10.5rem]">
            <div className="landing-stat-number">
              24<span className="landing-stat-slash">/</span>7
            </div>
            <div className="landing-stat-label">Market Vigilance</div>
          </div>
        </div>
      </motion.div>
    </section>
  );
}
