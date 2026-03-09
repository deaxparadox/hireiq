import React from 'react';  
import heroImage from '@/assets/4_SdjkdS98aKH76I8eD0_qjw.webp';

interface LandingPageProps {
  onNavigate: (page: string) => void;
  onOpenLogin?: () => void;
}

export default function LandingPage({ onNavigate, onOpenLogin }: LandingPageProps) {
  const handleSignIn = () => {
    if (onOpenLogin) {
      onOpenLogin();
    } else {
      onNavigate('login');
    }
  };

  const PAD = 'clamp(48px, 8vw, 128px)';

  return (
    <div
      className="medium-landing w-full bg-[#F6F4ED]"
      style={{ height: '100vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}
    >

      {/* ─────────── HEADER  75px ─────────── */}
      <header
        className="shrink-0 bg-[#F6F4ED] border-b border-black"
        style={{ height: '75px' }}
      >
        <div
          className="w-full h-full flex items-center justify-between"
          style={{ paddingLeft: PAD, paddingRight: PAD }}
        >
          <span className="medium-logo text-[28px] font-semibold text-[#242424] tracking-[-0.01em] cursor-default select-none">
          Trajectry
          </span>

          {/* Desktop nav — no hover effects */}
          <div className="hidden md:flex items-center" style={{ gap: '28px' }}>
            <a
              href="#story"
              className="text-[14px] text-[#242424] no-underline leading-none"
            >
              Our story
            </a>
            <button
              type="button"
              onClick={handleSignIn}
              className="text-[14px] text-[#242424] bg-transparent border-0 cursor-pointer leading-none p-0"
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => onNavigate('explore')}
              className="px-[18px] py-[9px] rounded-full bg-[#242424] text-[#fff] text-[14px] font-medium border-0 cursor-pointer whitespace-nowrap"
            >
              Get started
            </button>
          </div>

          {/* Mobile — only Get started */}
          <div className="flex md:hidden items-center">
            <button
              type="button"
              onClick={() => onNavigate('explore')}
              className="px-4 py-2 rounded-full bg-[#242424] text-[#fff] text-[14px] font-medium border-0 cursor-pointer"
            >
              Get started
            </button>
          </div>
        </div>
      </header>

      {/* ─────────── HERO ─────────── */}
      <main
        className="flex items-stretch overflow-hidden"
        style={{ flex: '1 1 0', minHeight: 0 }}
      >
        <div
          className="flex flex-col justify-center shrink-0 pr-4 mt-20 gap-4"
          style={{
            paddingLeft: PAD,
            width: 'clamp(420px, 58%, 860px)',
          }}
        >
          <h1
            className="medium-hero-title font-medium text-[#242424]"
            style={{
              fontSize: 'clamp(48px, 6.2vw, 72px)',
              lineHeight: 1.02,
              letterSpacing: '-0.035em',
              marginBottom: '1rem',
            }}
          >
            Recruitment is<br />
            broken We have fixed it.
          </h1>

          <p
            className="medium-hero-sub text-[#6b6b6b]"
            style={{
              fontSize: 'clamp(16px, 1.5vw, 20px)',
              lineHeight: 1.55,
              marginBottom: '1.8rem',
              maxWidth: '820px',
            }}
          >
            Career intelligence that maps your skills to real opportunities
            — companies, roles, and industries ranked by your fit.
          </p>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => onNavigate('explore')}
              className="medium-cta rounded-full bg-[#242424] text-[#fff] font-medium border-0 cursor-pointer hover:bg-[#000] transition-colors"
              style={{ fontSize: '18px', padding: '11px 22px' }}
            >
              Explore
            </button>
            <button
              type="button"
              onClick={handleSignIn}
              className="medium-cta-outline rounded-full bg-transparent text-[#242424] font-medium border border-[#242424] cursor-pointer hover:bg-[rgba(0,0,0,0.06)] transition-colors"
              style={{ fontSize: '18px', padding: '11px 22px' }}
            >
              Personalise
            </button>
          </div>
        </div>

        <div className="hidden lg:flex flex-1 items-end justify-end overflow-hidden">
          <img
            src={heroImage}
            alt="Career intelligence illustration"
            style={{ height: '90%', width: 'auto', maxWidth: 'none', display: 'block', objectFit: 'contain', objectPosition: 'right bottom' }}
          />
        </div>
      </main>

    
      <footer
        className="shrink-0 bg-[#242424] min-[900px]:bg-transparent min-[900px]:border-t min-[900px]:border-black"
        style={{ height: '69px' }}
      >
        <div
          className="hidden min-[900px]:flex w-full h-full flex-wrap items-center justify-center gap-x-3.5 text-[13px] font-normal text-[#6b6b6b]"
          style={{ paddingLeft: '12%', paddingRight: '22%' }}
        >
          <a href="#help" className="no-underline">Help</a>
          <a href="#status" className="no-underline">Status</a>
          <a href="#about" className="no-underline">About</a>
          <a href="#careers" className="no-underline">Careers</a>
          <a href="#press" className="no-underline">Press</a>
          <a href="#blog" className="no-underline">Blog</a>
          <a href="#privacy" className="no-underline">Privacy</a>
          <a href="#rules" className="no-underline">Rules</a>
          <a href="#terms" className="no-underline">Terms</a>
          <a href="#tts" className="no-underline">Text to speech</a>
        </div>
        <div
          className="flex min-[900px]:hidden w-full h-full items-center justify-end gap-x-3.5 text-[13px] font-normal text-[#F6F4ED]"
          style={{ paddingLeft: '12%', paddingRight: '22%' }}
        >
          <a href="#about" className="no-underline">About</a>
          <a href="#help" className="no-underline">Help</a>
          <a href="#terms" className="no-underline">Terms</a>
          <a href="#privacy" className="no-underline">Privacy</a>
        </div>
      </footer>

    </div>
  );
}
