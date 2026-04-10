'use client';

import React from 'react';
import LandingLayout from '@/components/landing/LandingLayout';

export default function PrivacyPage() {
  return (
    <LandingLayout>
      <main className="flex-1 bg-white py-20 px-[var(--landing-pad)]">
        <div className="max-w-3xl mx-auto">
          <h1 
            className="text-4xl md:text-6xl font-normal mb-8" 
            style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--landing-text)' }}
          >
            Privacy Policy
          </h1>
          
          <div className="prose prose-lg max-w-none text-[var(--landing-text-muted)] leading-relaxed space-y-8" style={{ fontFamily: 'var(--font-family-manrope)' }}>
            <p className="text-sm uppercase tracking-widest font-bold text-[var(--landing-accent)]">Last Updated: April 10, 2026</p>
            
            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>1. Information We Collect</h2>
              <p>
                We collect information you provide directly to us, such as when you create an account, upload a resume, or interact with Akira. This includes:
              </p>
              <ul className="list-disc pl-6 space-y-2">
                <li>Professional history and skills</li>
                <li>Contact information</li>
                <li>Preferences and career goals</li>
                <li>Interactions with our AI agent</li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>2. How We Use Your Information</h2>
              <p>
                We use your data to:
              </p>
              <ul className="list-disc pl-6 space-y-2">
                <li>Provide personalised career strategies</li>
                <li>Improve our AI models and algorithms</li>
                <li>Communicate with you about your account</li>
                <li>Match you with relevant opportunities</li>
              </ul>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>3. Data Sharing & Security</h2>
              <p>
                We do not sell your personal data. We share information only with service providers required for Platform operation (e.g., cloud hosting) or as required by law. We implement industry-standard security measures to protect your data.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>4. AI Processing</h2>
              <p>
                Your data is processed by language models to generate insights. While we use advanced privacy-preserving techniques, you should avoid sharing sensitive personal information that is not required for career strategy.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>5. Your Rights</h2>
              <p>
                You have the right to access, correct, or delete your personal information. You can manage most of these settings directly within your profile, or contact us for assistance.
              </p>
            </section>

            <section className="space-y-4">
              <h2 className="text-2xl font-bold text-[var(--landing-text)]" style={{ fontFamily: 'var(--font-family)' }}>6. Cookies</h2>
              <p>
                We use cookies and similar technologies to enhance your experience and analyze usage patterns. You can control cookie settings through your browser.
              </p>
            </section>
          </div>
        </div>
      </main>
    </LandingLayout>
  );
}
