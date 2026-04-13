'use client';

import React, { useRef, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { Suspense } from 'react';
import { motion, useInView } from 'framer-motion';
import { TextScramble } from '@/components/ui/text-scramble';
import { useAuth } from '@/hooks/useAuth';
import LandingLayout from './LandingLayout';
import UnderstandingSection from './UnderstandingSection';
import TestimonialSection from './TestimonialSection';

// Count-up animation for stats
function CountUp({ target, suffix = '' }: { target: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });
  useEffect(() => {
    if (!inView || !ref.current) return;
    const duration = 1800;
    const startTime = performance.now();
    const tick = (now: number) => {
      const progress = Math.min((now - startTime) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      if (ref.current) ref.current.textContent = Math.round(eased * target) + suffix;
      if (progress < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }, [inView, target, suffix]);
  return <span ref={ref}>0{suffix}</span>;
}

export default function LandingPage() {
  const { user } = useAuth();
  return (
    <LandingLayout currentPage="home">
      <main className="flex flex-col flex-1 selection:bg-[var(--landing-accent)]/30" style={{ backgroundColor: 'var(--landing-bg)' }}>

        {/* ────────── SECTION 1: HERO ────────── */}
        <section
          className="flex shrink-0 min-h-[93vh] items-stretch overflow-hidden relative"
          style={{ paddingLeft: 'var(--landing-pad)' }}
        >
          <div
            className="flex flex-col justify-center shrink-0 pr-4 mt-[-40px] gap-8 z-10"
            style={{ width: 'clamp(450px, 52%, 950px)' }}
          >
            <motion.h1
              className="font-normal"
              initial={{ opacity: 0, y: 28 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
              style={{
                color: 'var(--landing-text)',
                fontSize: 'clamp(44px, 4.5vw, 80px)',
                lineHeight: 0.95,
                marginBottom: '0.5rem',
                fontFamily: 'var(--font-family-manrope)',
                fontWeight: 600,
              }}
            >
              Never apply <br />
              to a <TextScramble as="span" className="text-[var(--landing-accent)]" duration={1.2} speed={0.08}>random</TextScramble> job again
            </motion.h1>

            <motion.p
              className="text-xl md:text-2xl text-[var(--landing-text-muted)] font-normal leading-relaxed max-w-xl"
              initial={{ opacity: 0, y: 28 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1], delay: 0.15 }}
            >
              Trajectry is an AI agent that understands you and the labor market.
              It will target the right‑fit companies and the people who can hire you.
            </motion.p>

            <motion.div
              className="flex flex-wrap items-center gap-4"
              initial={{ opacity: 0, y: 28 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1], delay: 0.3 }}
            >
              <Link
                href="/app"
                className="rounded-xl font-medium border-0 cursor-pointer hover:opacity-90 hover:scale-[1.02] hover:shadow-lg active:scale-[0.98] transition-all duration-200 inline-block text-center no-underline"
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
                href={user ? "/app" : "/auth/signup"}
                className="rounded-xl font-medium border cursor-pointer hover:bg-black/5 hover:scale-[1.02] active:scale-[0.98] transition-all duration-200 inline-block text-center no-underline"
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
            </motion.div>
          </div>

          <motion.div
            className="hidden lg:flex flex-1 items-end justify-end min-h-0 pr-10 pt-4 pb-0 z-0"
            initial={{ opacity: 0, x: 40 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1], delay: 0.2 }}
            style={{ height: '90%', position: 'absolute', right: 0, top: 0, width: '50%' }}
          >
            <div
              className="relative h-full w-full max-w-4xl scale-110 origin-right-bottom"
              style={{
                WebkitMaskImage: 'linear-gradient(to right, transparent 0%, black 30%, black 100%)',
                maskImage: 'linear-gradient(to right, transparent 0%, black 30%, black 100%)'
              }}
            >
              <Image
                src="/Untitled.png"
                alt="Career intelligence: from your inputs to structured opportunities"
                fill
                className="object-contain object-right-bottom mix-blend-multiply opacity-90 brightness-[1] contrast-[1.8] saturate-[1.1]"
                sizes="40vw"
              />
            </div>
          </motion.div>
        </section>

        {/* ────────── SECTION 2: AKIRA ────────── */}
        <section className="py-32 px-[var(--landing-pad)] border-t border-black bg-[#F6F4ED] relative">
          <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center gap-16 md:gap-24">
            <motion.div
              className="flex-1 space-y-8"
              initial={{ opacity: 0, x: -40 }}
              whileInView={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
              viewport={{ once: true, margin: '-100px' }}
            >
              <div className="space-y-4">
                <h2 className="text-[12px] font-bold uppercase tracking-[0.2em] text-[var(--landing-accent)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                  Introducing Your Co-pilot
                </h2>
                <h3 className="text-6xl md:text-8xl font-normal leading-[0.95]" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)' }}>
                  Meet Akira.
                </h3>
              </div>
              <p className="text-xl md:text-2xl text-[var(--landing-text-muted)] font-normal leading-relaxed max-w-xl">
                Akira isn't just an AI; she's your dedicated career strategist.
                She works in the background 24/7, decoding labor markets to match you with roles that don't just fit your history, but your future.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-10 pt-12 border-t border-black/5">
                 <motion.div
                   className="space-y-4"
                   initial={{ opacity: 0, y: 20 }}
                   whileInView={{ opacity: 1, y: 0 }}
                   transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1], delay: 0.1 }}
                   viewport={{ once: true }}
                 >
                    <div className="w-12 h-12 rounded-2xl bg-white shadow-sm flex items-center justify-center border border-black/5">
                       <svg className="w-6 h-6 text-black" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
                    </div>
                    <p className="text-[20px] font-semibold text-[var(--landing-text)]">Autonomous Scanning</p>
                    <p className="text-[16px] text-[var(--landing-text-muted)] leading-relaxed">Constant vigilance across the hidden market to find your next move before it hits a public board.</p>
                 </motion.div>
                 <motion.div
                   className="space-y-4"
                   initial={{ opacity: 0, y: 20 }}
                   whileInView={{ opacity: 1, y: 0 }}
                   transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1], delay: 0.2 }}
                   viewport={{ once: true }}
                 >
                    <div className="w-12 h-12 rounded-2xl bg-white shadow-sm flex items-center justify-center border border-black/5">
                       <svg className="w-6 h-6 text-black" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" /></svg>
                    </div>
                    <p className="text-[20px] font-semibold text-[var(--landing-text)]">Strategic Outreach</p>
                    <p className="text-[16px] text-[var(--landing-text-muted)] leading-relaxed">Identifying decision makers and drafting personalised narratives that cut through the noise.</p>
                 </motion.div>
              </div>
            </motion.div>

            <motion.div
              className="flex-1 relative aspect-square w-full max-w-[540px] group"
              initial={{ opacity: 0, x: 40 }}
              whileInView={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1], delay: 0.1 }}
              viewport={{ once: true, margin: '-100px' }}
            >
               <div className="absolute inset-4 border border-black/10 rounded-2xl rotate-3 transition-transform duration-700 group-hover:rotate-0" />
               <div className="relative h-full w-full overflow-hidden rounded-2xl shadow-[0_40px_100px_-20px_rgba(0,0,0,0.1)] bg-white border border-black/10">
                 <Image src="/akira.png" alt="Meet Akira" fill className="object-cover transition-transform duration-700 hover:scale-105" priority />
                 <div className="absolute inset-0 bg-gradient-to-t from-black/20 via-transparent to-transparent" />
               </div>
            </motion.div>
          </div>
        </section>

         {/* ────────── SECTION 3: UNDERSTANDING STORY ────────── */}
         <UnderstandingSection />

         {/* ────────── SECTION 4: TESTIMONIAL STORY ────────── */}
         <TestimonialSection />

        {/* ────────── SECTION 5: PIPELINE ────────── */}
        <section className="pb-40 pt-50 bg-[#F6F4ED] px-[var(--landing-pad)] relative overflow-hidden">
          {/* Background pattern */}
          <div className="absolute inset-0 opacity-[0.03] pointer-events-none" style={{ backgroundImage: 'radial-gradient(circle at 1px 1px, black 1px, transparent 0)', backgroundSize: '40px 40px' }} />

          <motion.div
            className="max-w-4xl mx-auto text-center space-y-8 relative z-10"
            initial={{ opacity: 0, y: 40 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
            viewport={{ once: true, margin: '-100px' }}
          >
            <h3 className="text-5xl md:text-8xl font-normal leading-tight" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)', lineHeight: 0.95 }}>
              From First Look to Signed Offer.
            </h3>
            <p className="text-xl md:text-2xl text-[var(--landing-text-muted)] max-w-2xl mx-auto leading-relaxed">
              Trajectry isn't just about discovery. It's a full-lifecycle tool to track your target companies, manage outreach, and log interview progress.
            </p>
            <div className="pt-10">
              <Link
                href="/app"
                className="inline-flex items-center gap-4 px-[18px] py-[14px] bg-black text-white rounded-xl font-semibold text-[14px] hover:scale-[1.02] hover:translate-y-[-4px] active:scale-[0.98] transition-all shadow-[0_20px_50px_rgba(0,0,0,0.2)] hover:shadow-[0_40px_80px_rgba(0,0,0,0.3)]"
              >
                Launch Your Agent
              </Link>
            </div>

            <div className="pt-32 grid grid-cols-2 md:grid-cols-3 gap-12 border-t border-black/10">
               <motion.div
                 className="space-y-2 group/stat cursor-default"
                 initial={{ opacity: 0, y: 20 }}
                 whileInView={{ opacity: 1, y: 0 }}
                 transition={{ duration: 0.5, delay: 0 }}
                 viewport={{ once: true }}
               >
                  <p className="text-5xl font-normal font-serif transition-transform group-hover/stat:scale-110"><CountUp target={10} suffix="k+" /></p>
                  <p className="text-[10px] uppercase tracking-widest opacity-50 font-black">Companies Scanned</p>
               </motion.div>
               <motion.div
                 className="space-y-2 group/stat cursor-default"
                 initial={{ opacity: 0, y: 20 }}
                 whileInView={{ opacity: 1, y: 0 }}
                 transition={{ duration: 0.5, delay: 0.1 }}
                 viewport={{ once: true }}
               >
                  <p className="text-5xl font-normal font-serif transition-transform group-hover/stat:scale-110">1s</p>
                  <p className="text-[10px] uppercase tracking-widest opacity-50 font-black">Latency Matching</p>
               </motion.div>
               <motion.div
                 className="space-y-2 group/stat cursor-default"
                 initial={{ opacity: 0, y: 20 }}
                 whileInView={{ opacity: 1, y: 0 }}
                 transition={{ duration: 0.5, delay: 0.2 }}
                 viewport={{ once: true }}
               >
                  <p className="text-5xl font-normal font-serif transition-transform group-hover/stat:scale-110">24/7</p>
                  <p className="text-[10px] uppercase tracking-widest opacity-50 font-black">Market Vigilance</p>
               </motion.div>
            </div>
          </motion.div>
        </section>

      </main>
    </LandingLayout>
  );
}
