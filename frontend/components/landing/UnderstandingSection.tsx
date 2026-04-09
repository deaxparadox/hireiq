'use client';

import React, { useRef } from 'react';
import Image from 'next/image';
import { motion, useScroll, useSpring, useTransform } from 'framer-motion';

const POINTS = [
  {
    title: 'Signals, not just keywords',
    body: "We capture the patterns behind your profile: what you're good at, what drives you, and what kind of environment helps you do your best.",
  },
  {
    title: 'Structured understanding',
    body: 'Those signals are organized into a decision graph that reflects your strengths, motivations, work style, and career direction.',
  },
  {
    title: 'Precision Matching',
    body: 'Instead of throwing jobs at you, Akira identifies companies that fit and shows why they fit — from culture to ownership to trajectory.',
  },
];

// Bezier alpha: 0 → peak → 0 across [start, mid, end]
function useCardAlpha(
  smooth: ReturnType<typeof useSpring>,
  start: number,
  mid: number,
  end: number
) {
  return useTransform(smooth, [start, mid, end], [0, 0.055, 0]);
}

export default function UnderstandingSection() {
  const containerRef = useRef<HTMLDivElement>(null);

  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ['start start', 'end end'],
  });

  // High-response spring for "instant" scroll tracking (removes lag/ping feel)
  const smooth = useSpring(scrollYProgress, {
    stiffness: 300,
    damping: 40,
    mass: 0.5,
  });

  // Calculate high-performance shared highlighter position
  // Re-calculated for h-[180px] + gap-4 (16px) -> offset = 196/180 = 1.0888 -> 108.9%
  const highlightY = useTransform(smooth, 
    [0, 0.38, 0.42, 0.68, 0.72, 1], 
    ["0%", "0%", "108.9%", "108.9%", "217.8%", "217.8%"]
  );

  const highlightOpacity = useTransform(smooth, 
    [0, 0.1, 0.9, 1], 
    [0.06, 0.06, 0.06, 0.06]
  );

  // Each card gets a subtle content fade - also tightened for snappiness
  const contentAlpha0 = useTransform(smooth, [0, 0.1, 0.38, 0.42], [1, 1, 1, 0.3]);
  const contentAlpha1 = useTransform(smooth, [0.38, 0.42, 0.68, 0.72], [0.3, 1, 1, 0.3]);
  const contentAlpha2 = useTransform(smooth, [0.68, 0.72, 1, 1], [0.3, 1, 1, 1]);

  const contentAlphas = [contentAlpha0, contentAlpha1, contentAlpha2];

  return (
    <section className="relative w-full !border-t-0" id="how-it-works" ref={containerRef}>
      <div className="max-w-7xl mx-auto px-[20px] relative" style={{ height: '280vh' }}>
        <div className="sticky top-0 h-screen flex mb-30 flex-col md:flex-row gap-16 md:gap-32 items-center py-24 md:py-32">

          {/* Left: Visual */}
          <div className="hidden md:block w-1/2 relative h-[65vh]">
            <div className="relative h-full w-full max-w-lg mx-auto overflow-hidden rounded-[48px] shadow-[0_40px_120px_-20px_rgba(0,0,0,0.18)] bg-white border border-black/5 group">
              <Image
                src="/landing/understanding-visual.png"
                alt="AI Career Intelligence"
                fill
                className="object-cover transition-transform duration-700 group-hover:scale-105"
                priority
              />
              <div className="absolute inset-0 bg-gradient-to-tr from-black/20 via-transparent to-white/10" />
            </div>
            <div className="absolute -top-10 -left-10 w-40 h-40 bg-[var(--landing-accent)]/5 rounded-full blur-3xl opacity-50" />
            <div
              className="absolute inset-0 -z-10 pointer-events-none opacity-[0.03]"
              style={{ backgroundImage: 'radial-gradient(circle at 1px 1px, black 1px, transparent 0)', backgroundSize: '32px 32px' }}
            />
          </div>

          {/* Right: Fixed points */}
          <div className="w-full md:w-1/2 flex flex-col h-full justify-center">

            {/* Header - Aligned with Section 2 */}
            <div className="mb-4 max-w-2xl pb-6 border-b border-black/5">
              <h3
                className="text-6xl md:text-8xl font-normal tracking-tight"
                style={{
                  fontFamily: 'var(--font-family-serif)',
                  color: 'var(--landing-text)',
                  lineHeight: 0.95,
                }}
              >
                We understand you before we match you.
              </h3>
            </div>

            {/* Points Container */}
            <div className="flex flex-col gap-4 max-w-2xl relative">
              
              {/* Shared Highlighter Pill - Polished with border/glass */}
              <motion.div 
                className="absolute left-0 w-full h-[180px] bg-black rounded-2xl -z-10 border border-black/[0.03] shadow-[0_8px_30px_rgb(0,0,0,0.02)]"
                style={{ 
                  y: highlightY,
                  opacity: highlightOpacity,
                }}
              />

              {POINTS.map((pt, i) => {
                const alpha = contentAlphas[i];
                // Map alpha range to a slight vertical glide (10px -> 0px)
                const yOffset = useTransform(alpha, [0.3, 1], [10, 0]);
                
                return (
                  <motion.div
                    key={i}
                    style={{ 
                      opacity: alpha,
                      y: yOffset
                    }}
                    className="relative px-6 py-8 rounded-2xl h-[180px] flex flex-col justify-center"
                  >
                    <div className="flex flex-col gap-3">
                      <h4
                        className="text-2xl md:text-[32px] font-bold tracking-tight"
                        style={{ color: 'var(--landing-text)', lineHeight: 1.1 }}
                      >
                        {pt.title}
                      </h4>
                      <p className="text-base md:text-[19px] text-[var(--landing-text-muted)] leading-relaxed font-medium max-w-xl">
                        {pt.body}
                      </p>
                    </div>
                  </motion.div>
                );
              })}
            </div>
          </div>

        </div>
      </div>
    </section>
  );
}