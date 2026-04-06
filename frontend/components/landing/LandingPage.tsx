'use client';

import React from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { Suspense } from 'react';
import { TextScramble } from '@/components/ui/text-scramble';
import LandingLayout from './LandingLayout';

export default function LandingPage() {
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
            <h1
              className="font-normal"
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
            </h1>

            <p className="text-xl md:text-2xl text-[var(--landing-text-muted)] font-normal leading-relaxed max-w-xl">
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

          <div 
            className="hidden lg:flex flex-1 items-end justify-end min-h-0 pr-10 pt-4 pb-0 z-0" 
            style={{ height: '90%', position: 'absolute', right: 0, top: 0, width: '50%' }}
          >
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
        </section>

        <section className="py-32 px-[var(--landing-pad)] border-t border-black bg-[#F6F4ED] relative">
          <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center gap-16 md:gap-24">
            <div className="flex-1 space-y-8">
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
                 <div className="space-y-4">
                    <div className="w-12 h-12 rounded-2xl bg-white shadow-sm flex items-center justify-center border border-black/5">
                       <svg className="w-6 h-6 text-black" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
                    </div>
                    <p className="text-[20px] font-semibold text-[var(--landing-text)]">Autonomous Scanning</p>
                    <p className="text-[16px] text-[var(--landing-text-muted)] leading-relaxed">Constant vigilance across the hidden market to find your next move before it hits a public board.</p>
                 </div>
                 <div className="space-y-4">
                    <div className="w-12 h-12 rounded-2xl bg-white shadow-sm flex items-center justify-center border border-black/5">
                       <svg className="w-6 h-6 text-black" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" /></svg>
                    </div>
                    <p className="text-[20px] font-semibold text-[var(--landing-text)]">Strategic Outreach</p>
                    <p className="text-[16px] text-[var(--landing-text-muted)] leading-relaxed">Identifying decision makers and drafting personalised narratives that cut through the noise.</p>
                 </div>
              </div>
            </div>

            <div className="flex-1 relative aspect-square w-full max-w-[540px] group">
               <div className="absolute inset-4 border border-black/10 rounded-2xl rotate-3 transition-transform duration-700 group-hover:rotate-0" />
               <div className="relative h-full w-full overflow-hidden rounded-2xl shadow-[0_40px_100px_-20px_rgba(0,0,0,0.1)] bg-white border border-black/10">
                 <Image src="/akira.png" alt="Meet Akira" fill className="object-cover transition-transform duration-[3s] hover:scale-110" priority />
                 <div className="absolute inset-0 bg-gradient-to-t from-black/20 via-transparent to-transparent" />
               </div>
            </div>
          </div>
        </section>

        {/* ────────── SECTION 3: INTELLIGENCE ────────── */}
        <section className="py-32 px-[var(--landing-pad)] border-t border-black bg-white group/intel overflow-hidden">
          <div className="max-w-7xl mx-auto flex flex-col-reverse md:flex-row items-center gap-16 md:gap-32">
            <div className="flex-1 relative w-full aspect-[4/3] md:aspect-auto md:h-[600px] rounded-3xl overflow-hidden border border-black/5 shadow-2xl">
               <Image src="/graph_ui.png" alt="Intelligence Graph" fill className="object-cover transition-transform duration-700 group-hover/intel:scale-[1.02]" />
               <div className="absolute top-8 left-8 bg-white/90 backdrop-blur-sm border border-black/5 p-4 rounded-xl shadow-lg animate-bounce-slow">
                 <div className="flex items-center gap-3">
                    <div className="p-2 bg-emerald-50 rounded-lg"><svg className="w-5 h-5 text-emerald-600" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg></div>
                    <div className="space-y-0.5"><p className="text-xs font-bold uppercase tracking-tight opacity-40">Match Quality</p><p className="text-sm font-semibold">9.4/10 Intelligence Score</p></div>
                 </div>
               </div>
            </div>
            
            <div className="flex-1 space-y-10">
              <div className="space-y-4">
                <h3 className="text-5xl md:text-7xl font-normal leading-tight" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)', lineHeight: 0.95 }}>
                  Deep Ontology <br />Matching. 
                </h3>
                <p className="text-xl md:text-2xl text-[var(--landing-text-muted)] font-normal leading-relaxed">
                  Keywords are for robots. Akira builds a custom graph of your personality, skills, and values to find companies that share your DNA.
                </p>
              </div>

              <div className="space-y-6">
                <div className="flex gap-4 p-6 rounded-2xl hover:bg-[#F6F4ED] transition-colors group/item cursor-default">
                  <span className="text-2xl opacity-20 transition-opacity group-hover/item:opacity-100 italic" style={{ fontFamily: 'var(--font-family-serif)' }}>01</span>
                  <div>
                    <h4 className="text-lg font-semibold pb-1">Contextual Awareness</h4>
                    <p className="text-[var(--landing-text-muted)]">Mapping your history to current market gaps that standard job boards miss.</p>
                  </div>
                </div>
                <div className="flex gap-4 p-6 rounded-2xl hover:bg-[#F6F4ED] transition-colors group/item cursor-default">
                  <span className="text-2xl opacity-20 transition-opacity group-hover/item:opacity-100 italic" style={{ fontFamily: 'var(--font-family-serif)' }}>02</span>
                  <div>
                    <h4 className="text-lg font-semibold pb-1">Cultural Pulse</h4>
                    <p className="text-[var(--landing-text-muted)]">Evaluating company mission and team dynamics against your personal drivers.</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ────────── SECTION 4: PIPELINE ────────── */}
        <section className="py-40 bg-[#F6F4ED] px-[var(--landing-pad)] border-t border-black relative overflow-hidden group/pipeline">
          {/* Background pattern */}
          <div className="absolute inset-0 opacity-[0.03] pointer-events-none" style={{ backgroundImage: 'radial-gradient(circle at 1px 1px, black 1px, transparent 0)', backgroundSize: '40px 40px' }} />
          
          <div className="max-w-4xl mx-auto text-center space-y-8 relative z-10">
            <h3 className="text-5xl md:text-8xl font-normal leading-tight" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)', lineHeight: 0.95 }}>
              From First Look <br />to Signed Offer.
            </h3>
            <p className="text-xl md:text-2xl text-[var(--landing-text-muted)] max-w-2xl mx-auto leading-relaxed">
              Trajectry isn't just about discovery. It's a full-lifecycle tool to track your target companies, manage outreach, and log interview progress.
            </p>
            <div className="pt-10">
              <Link
                href="/app"
                className="inline-flex items-center gap-4 px-12 py-6 bg-black text-white rounded-full font-semibold text-xl hover:scale-[1.02] active:scale-[0.98] transition-all shadow-[0_20px_50px_rgba(0,0,0,0.2)] hover:shadow-[0_40px_80px_rgba(0,0,0,0.3)] group-hover/pipeline:translate-y-[-4px]"
              >
                Launch Your Agent
                <svg className="w-5 h-5 transition-transform group-hover/pipeline:translate-x-1" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" /></svg>
              </Link>
            </div>
            
            <div className="pt-32 grid grid-cols-2 md:grid-cols-4 gap-12 border-t border-black/10">
               <div className="space-y-2 group/stat cursor-default">
                  <p className="text-5xl font-normal font-serif transition-transform group-hover/stat:scale-110">10k+</p>
                  <p className="text-[10px] uppercase tracking-widest opacity-50 font-black">Companies Scanned</p>
               </div>
               <div className="space-y-2 group/stat cursor-default">
                  <p className="text-5xl font-normal font-serif transition-transform group-hover/stat:scale-110">1s</p>
                  <p className="text-[10px] uppercase tracking-widest opacity-50 font-black">Latency Matching</p>
               </div>
               <div className="space-y-2 group/stat cursor-default">
                  <p className="text-5xl font-normal font-serif transition-transform group-hover/stat:scale-110">24/7</p>
                  <p className="text-[10px] uppercase tracking-widest opacity-50 font-black">Market Vigilance</p>
               </div>
               <div className="space-y-2 group/stat cursor-default">
                  <p className="text-5xl font-normal font-serif transition-transform group-hover/stat:scale-110">0</p>
                  <p className="text-[10px] uppercase tracking-widest opacity-50 font-black">Cold Outreach</p>
               </div>
            </div>
          </div>
        </section>

      </main>
    </LandingLayout>
  );
}
