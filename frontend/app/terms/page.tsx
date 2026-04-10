'use client';

import React from 'react';
import LandingLayout from '@/components/landing/LandingLayout';

export default function TermsPage() {
  return (
    <LandingLayout>
      <main className="flex-1 bg-white py-20 px-[var(--landing-pad)]">
        <div className="max-w-3xl mx-auto">
          <h1 
            className="text-4xl md:text-6xl font-normal mb-8" 
            style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)' }}
          >
            Terms of Service
          </h1>
          
          <div className="prose prose-lg max-w-none text-[var(--landing-text-muted)] leading-relaxed space-y-8" style={{ fontFamily: 'var(--font-family-manrope)' }}>
            <p className="text-sm uppercase tracking-widest font-bold text-[var(--landing-accent)]">Last Updated: April 10, 2026</p>
            
            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>1. Acceptance of Terms</h2>
              <p>
                By accessing or using Trajectry ("the Platform"), you agree to be bound by these Terms of Service. If you do not agree to these terms, please do not use our services.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>2. Description of Service</h2>
              <p>
                Trajectry is an AI-powered career discovery platform. We provide tools for career strategy, labor market analysis, and job search management. While we strive for accuracy, our AI-generated insights are for informational purposes.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>3. User Accounts</h2>
              <p>
                To access certain features, you must create an account. You are responsible for maintaining the confidentiality of your credentials and for all activities that occur under your account.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>4. Privacy & Data</h2>
              <p>
                Your use of Trajectry is also governed by our Privacy Policy. By using the Platform, you consent to the collection and use of information as described therein.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>5. Intellectual Property</h2>
              <p>
                All content, features, and functionality on the Platform are the exclusive property of Trajectry. You may not use our branding or content without express permission.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>6. Limitation of Liability</h2>
              <p>
                Trajectry provides services "as is" without any warranties. We are not liable for any career decisions, outcomes, or financial losses resulting from the use of our platform.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>7. Changes to Terms</h2>
              <p>
                We reserve the right to modify these terms at any time. We will notify users of significant changes, but continued use of the platform constitutes acceptance of the new terms.
              </p>
            </section>
          </div>
        </div>
      </main>
    </LandingLayout>
  );
}
