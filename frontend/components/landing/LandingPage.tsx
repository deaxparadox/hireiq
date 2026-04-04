'use client';

import React from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { motion } from 'framer-motion';
import LandingLayout from './LandingLayout';

export default function LandingPage() {
  return (
    <LandingLayout currentPage="home">
      <main className="flex flex-1 items-stretch min-h-0 overflow-hidden">
        <div
          className="flex flex-col justify-center shrink-0 pr-4 mt-10 gap-6"
          style={{
            paddingLeft: 'var(--landing-pad)',
            width: 'clamp(450px, 52%, 850px)',
          }}
        >
          <motion.h1
            className="font-normal"
            initial="hidden"
            animate="visible"
            variants={{
              visible: {
                transition: {
                  staggerChildren: 0.05,
                  delayChildren: 0.2,
                },
              },
            }}
            style={{
              color: 'var(--landing-text)',
              fontSize: 'clamp(44px, 6.5vw, 84px)',
              lineHeight: 1.05,
              marginBottom: '0.5rem',
              fontFamily: 'var(--font-family-serif)',
              letterSpacing: '-0.02em',
            }}
          >
            {"Never apply ".split("").map((char, index) => (
              <motion.span
                key={`line1-${index}`}
                variants={{
                  hidden: { opacity: 0, y: 5 },
                  visible: { opacity: 1, y: 0 },
                }}
                transition={{ duration: 0.1 }}
              >
                {char}
              </motion.span>
            ))}
            <br />
            {"to a random job again".split("").map((char, index) => (
              <motion.span
                key={`line2-${index}`}
                variants={{
                  hidden: { opacity: 0, y: 5 },
                  visible: { opacity: 1, y: 0 },
                }}
                transition={{ duration: 0.1 }}
              >
                {char}
              </motion.span>
            ))}
          </motion.h1>

          <p
            style={{
              color: 'var(--landing-text-muted)',
              fontSize: 'clamp(18px, 1.6vw, 22px)',
              lineHeight: 1.5,
              marginBottom: '1.2rem',
              maxWidth: '680px',
            }}
          >
            Trajectry is an AI agent that understands you and the labor market.
            It will target the right‑fit companies and the people who can hire you.
          </p>

          <div className="flex flex-wrap items-center gap-4">
            <Link
              href="/app"
              className="rounded-full font-medium border-0 cursor-pointer hover:opacity-90 transition-opacity inline-block text-center no-underline"
              style={{
                fontSize: '18px',
                padding: '12px 28px',
                backgroundColor: 'var(--landing-cta-bg)',
                color: 'var(--landing-cta-text)',
              }}
            >
              Explore
            </Link>
            <Link
              href="/app?view=profile"
              className="rounded-full font-medium border cursor-pointer hover:opacity-90 transition-colors inline-block text-center no-underline"
              style={{
                fontSize: '18px',
                padding: '12px 28px',
                backgroundColor: 'var(--landing-bg)',
                color: 'var(--landing-text)',
                borderColor: 'var(--landing-border)',
              }}
            >
              Personalise
            </Link>
          </div>
        </div>

        <div className="hidden lg:flex flex-1 items-end justify-end min-h-0 pr-10 pt-4 pb-0" style={{ height: '90%' }}>
          <div
            className="relative h-full w-full max-w-4xl scale-110 origin-right-bottom"
            style={{
              WebkitMaskImage: 'linear-gradient(to right, transparent 0%, black 20%, black 100%)',
              maskImage: 'linear-gradient(to right, transparent 0%, black 20%, black 100%)'
            }}
          >
            <Image
              src="/Untitled.png"
              alt="Career intelligence: from your inputs to structured opportunities"
              fill
              className="object-contain object-right-bottom mix-blend-multiply opacity-90"
              sizes="40vw"
            />
          </div>
        </div>
      </main>
    </LandingLayout>
  );
}
