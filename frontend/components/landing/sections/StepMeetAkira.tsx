import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';
import { SearchIcon, SendIcon, SettingsIcon, ChevronLeftIcon, LayoutIcon } from '../icons/LandingIcons';
import CardTopbar from './CardTopbar';

export default function StepMeetAkira() {
  return (
    <section style={{ padding: '60px 0' }}>
      <div
        className="grid grid-cols-1 md:grid-cols-2 gap-9 md:gap-16 items-center mx-auto"
        style={{ maxWidth: 'var(--landing-max-width)', padding: '0 var(--landing-pad)' }}
      >
        <motion.div
          initial="hidden"
          whileInView="visible"
          variants={fadeIn}
          transition={{ duration: 0.6 }}
          viewport={{ once: true, margin: '-80px' }}
        >
          <h3
            style={{
              fontFamily: 'var(--landing-serif)',
              fontSize: 'clamp(28px, 3.2vw, 40px)',
              lineHeight: 1.2,
              letterSpacing: '-0.015em',
              fontWeight: 400,
              fontVariantNumeric: 'lining-nums',
              marginBottom: '16px',
            }}
          >
            1. Meet Akira
          </h3>
          <p style={{ fontSize: '15px', color: 'var(--landing-text-muted)', lineHeight: 1.7, maxWidth: '440px' }}>
            Your AI career navigator. Akira reads your experience, preferences, and trajectory to build a structured understanding of who you are — beyond keywords on a CV.
          </p>
          <div className="step-bullets">
            <div className="step-bullet">
              <div className="step-bullet-icon">
                <SearchIcon />
              </div>
              <div>
                <h4>Understands your unique path</h4>
                <p>Reads signals across your career to model where you&apos;re heading.</p>
              </div>
            </div>
            <div className="step-bullet">
              <div className="step-bullet-icon">
                <SendIcon />
              </div>
              <div>
                <h4>Recommends opportunities strategically</h4>
                <p>Not random postings — companies aligned with your trajectory.</p>
              </div>
            </div>
          </div>
        </motion.div>

        <motion.div
          className="step-card"
          initial={{ opacity: 0, x: 20 }}
          whileInView={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          viewport={{ once: true, margin: '-80px' }}
        >
          <CardTopbar label="app.trajectry.ai" />
          <div style={{ padding: 0 }}>
            <div className="akira-sidebar">
              <div className="akira-nav">
                <div className="akira-nav-header">
                  <div className="akira-nav-avatar">Ak</div>
                  <span>Akira</span>
                </div>
                <div className="akira-nav-item">
                  <ChevronLeftIcon />
                  View profile
                </div>
                <div className="akira-nav-item active">
                  <SettingsIcon />
                  Signals
                </div>
                <div className="akira-nav-item">
                  <SendIcon />
                  Outreach
                </div>
                <div className="akira-nav-item">
                  <LayoutIcon />
                  Pipeline
                </div>
              </div>
              <div className="akira-main">
                <div className="akira-profile-row">
                  <div className="akira-avatar">JV</div>
                  <div>
                    <div className="akira-profile-name">Julia de Vries</div>
                    <div className="akira-profile-role">Product Designer · Utrecht, NL</div>
                  </div>
                </div>
                <div className="signal-grid">
                  <div className="signal-cell">
                    <div className="signal-label">Primary signal</div>
                    <div className="signal-value">Design Systems</div>
                  </div>
                  <div className="signal-cell">
                    <div className="signal-label">Career vector</div>
                    <div className="signal-value">IC → Design Lead</div>
                  </div>
                  <div className="signal-cell">
                    <div className="signal-label">Industry fit</div>
                    <div className="signal-value">B2B SaaS, FinTech</div>
                  </div>
                  <div className="signal-cell">
                    <div className="signal-label">Trajectory</div>
                    <div className="signal-value" style={{ color: 'var(--landing-accent)' }}>87 / 100</div>
                  </div>
                </div>
                <div className="outreach-heading">Outreach queue</div>
                <div className="outreach-item">
                  <div className="outreach-left">
                    <div className="outreach-dot" style={{ background: '#1a73e8' }}>M</div>
                    <div>
                      <div className="outreach-name">Miro</div>
                      <div className="outreach-role">Sr. Product Designer</div>
                    </div>
                  </div>
                  <div className="fit-badge fit-high">94%</div>
                </div>
                <div className="outreach-item">
                  <div className="outreach-left">
                    <div className="outreach-dot" style={{ background: '#111' }}>B</div>
                    <div>
                      <div className="outreach-name">Bunq</div>
                      <div className="outreach-role">Design Lead</div>
                    </div>
                  </div>
                  <div className="fit-badge fit-high">89%</div>
                </div>
                <div className="outreach-item">
                  <div className="outreach-left">
                    <div className="outreach-dot" style={{ background: '#7C3AED' }}>M</div>
                    <div>
                      <div className="outreach-name">MessageBird</div>
                      <div className="outreach-role">Principal Designer</div>
                    </div>
                  </div>
                  <div className="fit-badge fit-med">81%</div>
                </div>
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
