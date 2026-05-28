import React from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../../data/employerLandingData';

export default function EmployerHeroSection() {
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
          Meet Arika, your AI hiring partner
        </div>
        <h1 className="landing-h1-hero">
          Never post into the void again
        </h1>
        <p className="landing-body-center mb-10">
          Trajectry is an AI agent that understands your roles and the talent market.
          It surfaces right-fit candidates and connects you directly with the people who can do the job.
        </p>
        <div className="flex gap-3.5 justify-center flex-wrap">
          <Link href="/employer/auth/login" className="landing-btn-outline">
            Explore Matches
          </Link>
          <Link href="/employer/auth/signup" className="landing-btn-primary">
            Personalise My Path
          </Link>
        </div>
        <div className="flex flex-wrap justify-center gap-10 md:gap-16 mt-14">
          <div className="flex min-w-[7.5rem] max-w-[12rem] flex-1 flex-col items-center text-center sm:min-w-0 sm:max-w-none sm:flex-none sm:basis-[10.5rem]">
            <div className="landing-stat-number">10<span>k+</span></div>
            <div className="landing-stat-label">Candidates Sourced</div>
          </div>
          <div className="flex min-w-[7.5rem] max-w-[12rem] flex-1 flex-col items-center text-center sm:min-w-0 sm:max-w-none sm:flex-none sm:basis-[10.5rem]">
            <div className="landing-stat-number">
              1<span id="seconds-symbol">s</span>
            </div>
            <div className="landing-stat-label">Match Latency</div>
          </div>
          <div className="flex min-w-[7.5rem] max-w-[12rem] flex-1 flex-col items-center text-center sm:min-w-0 sm:max-w-none sm:flex-none sm:basis-[10.5rem]">
            <div className="landing-stat-number">
              24<span className="landing-stat-slash">/</span>7
            </div>
            <div className="landing-stat-label">Talent Vigilance</div>
          </div>
        </div>
      </motion.div>
    </section>
  );
}
