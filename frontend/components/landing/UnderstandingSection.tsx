'use client';

import React, { useState, useRef, useEffect } from 'react';
import Image from 'next/image';
import { motion, AnimatePresence, useInView, useScroll, useTransform, useSpring } from 'framer-motion';
import { ShieldCheck, CheckCircle2, UserCheck, BriefcaseBusiness, Compass } from 'lucide-react';

const SIGNALS = [
  'Python', 'Product thinking', 'Leadership', 'Mission-driven',
  'Prefers autonomy', 'B2B SaaS', 'Commercial mindset', 'Analytical',
  'Rapid prototyping', 'Systems architecture', 'Cross-functional alignment', 'Growth mindset'
];

const CLUSTERS = [
  { label: 'Strengths', icon: <ShieldCheck size={14} />, signals: ['Python', 'Systems architecture', 'Analytical'] },
  { label: 'Work style', icon: <UserCheck size={14} />, signals: ['Leadership', 'Prefers autonomy', 'Cross-functional alignment'] },
  { label: 'Motivators', icon: <Compass size={14} />, signals: ['Mission-driven', 'Growth mindset'] },
  { label: 'Environment fit', icon: <BriefcaseBusiness size={14} />, signals: ['B2B SaaS', 'Rapid prototyping', 'Commercial mindset'] }
];

const MATCHES = [
  {
    company: 'Linear',
    tag: 'Product Engineer',
    match: '9.8',
    reasons: ['High ownership culture', 'Builder environment', 'Growth-stage fit'],
    logo: 'L'
  },
  {
    company: 'Ramp',
    tag: 'ML Lead',
    match: '9.4',
    reasons: ['Product + commercial crossover', 'Analytical mindset match', 'Fast-paced environment'],
    logo: 'R'
  }
];

function AnimatedStep({ children, containerRef }: { children: React.ReactNode, containerRef: React.RefObject<HTMLDivElement> }) {
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start end", "end start"]
  });

  // Strict 90-degree entry from the right, stay, and sweep back up-right
  const x = useTransform(scrollYProgress, [0, 0.25, 0.75, 1], [600, 0, 0, 600]);
  const y = useTransform(scrollYProgress, [0, 0.25, 0.75, 1], [0, 0, 0, -400]);
  const opacity = useTransform(scrollYProgress, [0, 0.1, 0.9, 1], [0, 1, 1, 0]);
  const scale = useTransform(scrollYProgress, [0, 0.15, 0.85, 1], [0.9, 1, 1, 0.9]);

  return (
    <motion.div style={{ x, y, opacity, scale }} className="space-y-6 max-w-lg">
      {children}
    </motion.div>
  );
}

export default function UnderstandingSection() {
  const containerRef = useRef<HTMLDivElement>(null);
  
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start start", "end end"]
  });

  // Liquid spring for a premium, heavy feel
  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 80,
    damping: 30,
    restDelta: 0.0001
  });

  // STEP 1 TRANSFORMS: Smooth fade starting at 0.28
  const s1Opacity = useTransform(smoothProgress, [0, 0.28, 0.33], [1, 1, 0]);
  const s1Y = useTransform(smoothProgress, [0, 0.28, 0.33], [0, 0, -60]);
  const s1Scale = useTransform(smoothProgress, [0, 0.28, 0.33], [1, 1, 0.95]);

  // STEP 2 TRANSFORMS: Smooth entry till 0.33, stays till 0.63, fades by 0.68
  const s2Opacity = useTransform(smoothProgress, [0.28, 0.33, 0.63, 0.68], [0, 1, 1, 0]);
  const s2Y = useTransform(smoothProgress, [0.28, 0.33, 0.63, 0.68], [60, 0, 0, -60]);
  const s2Scale = useTransform(smoothProgress, [0.28, 0.33, 0.63, 0.68], [0.95, 1, 1, 0.95]);

  // STEP 3 TRANSFORMS: Smooth entry from 0.63 to 0.68
  const s3Opacity = useTransform(smoothProgress, [0.63, 0.68, 1], [0, 1, 1]);
  const s3Y = useTransform(smoothProgress, [0.63, 0.68, 1], [60, 0, 0]);
  const s3Scale = useTransform(smoothProgress, [0.63, 0.68, 1], [0.95, 1, 1]);

  return (
    <section className="relative w-full !border-t-0" id="how-it-works" ref={containerRef}>
      {/* 400vh for generous scroll runway */}
      <div className="max-w-7xl mx-auto px-[var(--landing-pad)] relative" style={{ height: '400vh' }}>
        <div className="sticky top-0 h-screen flex flex-col md:flex-row gap-16 md:gap-32 items-stretch py-24 md:py-32">
          
          {/* Left Column: Visual Container */}
          <div className="hidden md:block w-1/2 relative h-full">
            <div className="relative h-full w-full max-w-md mx-auto flex items-center justify-center">
              
              {/* Step 1 Visual */}
              <motion.div 
                style={{ opacity: s1Opacity, scale: s1Scale, y: s1Y }}
                className="absolute inset-0 flex items-center justify-center pointer-events-none"
              >
                <div className="relative w-full h-[60vh] rounded-[32px] overflow-hidden">
                  <Image 
                    src="/landing/step1.png" 
                    alt="Signals Intelligence" 
                    fill 
                    className="object-cover scale-110"
                    priority
                  />
                </div>
              </motion.div>

              {/* Step 2 Visual */}
              <motion.div 
                style={{ opacity: s2Opacity, scale: s2Scale, y: s2Y }}
                className="absolute inset-0 flex items-center justify-center pointer-events-none"
              >
                <div className="relative w-full h-[60vh] rounded-[32px] overflow-hidden">
                  <Image 
                    src="/landing/step2.png" 
                    alt="Structured Understanding" 
                    fill 
                    className="object-cover"
                  />
                </div>
              </motion.div>

              {/* Step 3 Visual */}
              <motion.div 
                style={{ opacity: s3Opacity, scale: s3Scale, y: s3Y }}
                className="absolute inset-0 flex items-center justify-center pointer-events-none"
              >
                <div className="relative w-full h-[60vh] rounded-[32px] overflow-hidden">
                  <Image 
                    src="/landing/step3.png" 
                    alt="Perfect Matches" 
                    fill 
                    className="object-cover"
                  />
                </div>
              </motion.div>

               {/* Background Decorative */}
               <div className="absolute inset-0 pointer-events-none opacity-[0.03]" style={{ backgroundImage: 'radial-gradient(circle at 1px 1px, black 1px, transparent 0)', backgroundSize: '24px 24px' }} />
            </div>
          </div>

          {/* Right Column: Narrative Storyboard */}
          <div className="w-full md:w-1/2 flex flex-col justify-center h-full relative">
            
            {/* Step 1 Text */}
            <motion.div
              style={{ opacity: s1Opacity, y: s1Y, pointerEvents: s1Opacity.get() > 0.5 ? 'auto' : 'none' }}
              className="absolute inset-0 flex flex-col justify-center space-y-8"
            >
              <div className="space-y-6">
                <h3 className="text-5xl md:text-7xl font-normal tracking-tight" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)', lineHeight: 0.95 }}>
                  We understand you before we match you.
                </h3>
                <p className="text-xl md:text-2xl text-[var(--landing-text-muted)] font-normal leading-relaxed max-w-xl">
                  Akira turns your experience, preferences, values, and working style into a living profile graph.
                </p>
              </div>
              <div className="space-y-6 max-w-lg">
                <div className="flex items-center gap-4">
                  <span className="flex-none w-10 h-10 rounded-full bg-black text-white flex items-center justify-center font-bold text-sm shadow-lg">01</span>
                  <h4 className="text-2xl font-bold tracking-tight">Signals, not just keywords</h4>
                </div>
                <p className="text-lg text-gray-600 leading-relaxed font-medium pl-14">
                  We capture the patterns behind your profile: what you’re good at, what drives you, and what kind of environment helps you do your best.
                </p>
              </div>
            </motion.div>

            {/* Step 2 Text */}
            <motion.div
              style={{ opacity: s2Opacity, y: s2Y, pointerEvents: s2Opacity.get() > 0.5 ? 'auto' : 'none' }}
              className="absolute inset-0 flex flex-col justify-center space-y-6 max-w-lg"
            >
              <div className="flex items-center gap-4">
                <span className="flex-none w-10 h-10 rounded-full bg-black text-white flex items-center justify-center font-bold text-sm shadow-lg">02</span>
                <h4 className="text-2xl font-bold tracking-tight">Structured understanding</h4>
              </div>
              <p className="text-lg text-gray-600 leading-relaxed font-medium pl-14">
                Those signals are organized into a decision graph that reflects your strengths, motivations, work style, and career direction.
              </p>
            </motion.div>

            {/* Step 3 Text */}
            <motion.div
              style={{ opacity: s3Opacity, y: s3Y, pointerEvents: s3Opacity.get() > 0.5 ? 'auto' : 'none' }}
              className="absolute inset-0 flex flex-col justify-center space-y-6 max-w-lg"
            >
              <div className="flex items-center gap-4">
                <span className="flex-none w-10 h-10 rounded-full bg-black text-white flex items-center justify-center font-bold text-sm shadow-lg">03</span>
                <h4 className="text-2xl font-bold tracking-tight">Matching with reasons</h4>
              </div>
              <p className="text-lg text-gray-600 leading-relaxed font-medium pl-14">
                Instead of throwing jobs at you, Akira identifies companies that fit and shows why they fit — from culture to ownership to growth trajectory.
              </p>
            </motion.div>

          </div>

        </div>
      </div>
    </section>
  );
}
