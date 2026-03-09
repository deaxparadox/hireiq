'use client';

import React from 'react';
import Link from 'next/link';
import Image from 'next/image';
import LandingLayout from './LandingLayout';

export default function LandingPage() {
  return (
    <LandingLayout currentPage="home">
      <main className="flex flex-1 items-stretch min-h-0 overflow-hidden">
        <div
          className="flex flex-col justify-center shrink-0 pr-4 mt-20 gap-4"
          style={{
            paddingLeft: 'var(--landing-pad)',
            width: 'clamp(420px, 58%, 860px)',
          }}
        >
          <h1
            className="font-normal"
            style={{
              color: 'var(--landing-text)',
              fontSize: 'clamp(48px, 6.2vw, 72px)',
              lineHeight: 1.02,
              marginBottom: '1rem',
            }}
          >
           Never apply <br />
           to a random job again
          </h1>

          <p
            style={{
              color: 'var(--landing-text-muted)',
              fontSize: 'clamp(16px, 1.5vw, 20px)',
              lineHeight: 1.55,
              marginBottom: '1.8rem',
              maxWidth: '820px',
            }}
          >
            Trajectry is an AI agent that understands you and the labor market. 
            It will target the right‑fit companies and the people who can hire you.
          </p>

          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="/app"
              className="rounded-full font-medium border-0 cursor-pointer hover:opacity-90 transition-opacity inline-block text-center no-underline"
              style={{
                fontSize: '18px',
                padding: '11px 22px',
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
                padding: '11px 22px',
                backgroundColor: 'var(--landing-bg)',
                color: 'var(--landing-text)',
                borderColor: 'var(--landing-border)',
              }}
            >
              Personalise
            </Link>
          </div>
        </div>

        <div className="hidden lg:flex flex-1 items-end justify-end min-h-0 pr-4 pb-0" style={{ height: '90%' }}>
          <div className="relative h-full w-full max-w-2xl">
            <Image
              src="/PixVerse_Image_Effect_prompt_Minimalist_editor-removebg-preview.png"
              alt="Career intelligence: from your inputs to structured opportunities"
              fill
              className="object-contain object-right-bottom"
              sizes="50vw"
            />
          </div>
        </div>
      </main>
    </LandingLayout>
  );
}
