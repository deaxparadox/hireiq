import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../../data/employerLandingData';
import { SearchIcon, SendIcon, SettingsIcon, ChevronLeftIcon, LayoutIcon } from '@/components/shared/landing/LandingIcons';
import CardTopbar from '@/components/shared/landing/CardTopbar';

export default function EmployerStepMeetArika() {
  return (
    <section className="landing-section-step">
      <div className="landing-container grid grid-cols-1 md:grid-cols-2 gap-9 md:gap-16 items-center">
        <motion.div
          initial="hidden"
          whileInView="visible"
          variants={fadeIn}
          transition={{ duration: 0.6 }}
          viewport={{ once: true, margin: '-80px' }}
        >
          <h3 className="landing-h3">1. Meet Arika</h3>
          <p className="landing-body-sm max-w-[440px]">
            Your AI hiring partner. Arika talks through your role, reads your requirements, and builds a structured understanding of who you need — beyond a keyword job description.
          </p>
          <div className="step-bullets">
            <div className="step-bullet">
              <div className="step-bullet-icon">
                <SearchIcon />
              </div>
              <div>
                <h4>Understands the role you&apos;re hiring for</h4>
                <p>Reads your requirements to model the ideal candidate.</p>
              </div>
            </div>
            <div className="step-bullet">
              <div className="step-bullet-icon">
                <SendIcon />
              </div>
              <div>
                <h4>Surfaces candidates strategically</h4>
                <p>Not a flood of applicants — talent aligned with your role.</p>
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
          <div className="p-0">
            <div className="akira-sidebar">
              <div className="akira-nav">
                <div className="akira-nav-header">
                  <div className="akira-nav-avatar">Ar</div>
                  <span>Arika</span>
                </div>
                <div className="akira-nav-item">
                  <ChevronLeftIcon />
                  View role
                </div>
                <div className="akira-nav-item active">
                  <SettingsIcon />
                  Requirements
                </div>
                <div className="akira-nav-item">
                  <SendIcon />
                  Candidates
                </div>
                <div className="akira-nav-item">
                  <LayoutIcon />
                  Pipeline
                </div>
              </div>
              <div className="akira-main">
                <div className="akira-profile-row">
                  <div className="akira-avatar">PD</div>
                  <div>
                    <div className="akira-profile-name">Senior Product Designer</div>
                    <div className="akira-profile-role">Acme · Amsterdam, NL</div>
                  </div>
                </div>
                <div className="signal-grid">
                  <div className="signal-cell">
                    <div className="signal-label">Must-have</div>
                    <div className="signal-value">Design Systems</div>
                  </div>
                  <div className="signal-cell">
                    <div className="signal-label">Seniority</div>
                    <div className="signal-value">Senior → Lead</div>
                  </div>
                  <div className="signal-cell">
                    <div className="signal-label">Industry fit</div>
                    <div className="signal-value">B2B SaaS, FinTech</div>
                  </div>
                  <div className="signal-cell">
                    <div className="signal-label">Match pool</div>
                    <div className="signal-value text-landing-accent">240 found</div>
                  </div>
                </div>
                <div className="outreach-heading">Candidate introductions</div>
                <div className="outreach-item">
                  <div className="outreach-left">
                    <div className="outreach-dot bg-primary text-primary-foreground">1</div>
                    <div>
                      <div className="outreach-name">Candidate · Design Systems</div>
                      <div className="outreach-role">8 yrs · B2B SaaS</div>
                    </div>
                  </div>
                  <div className="fit-badge fit-high">94%</div>
                </div>
                <div className="outreach-item">
                  <div className="outreach-left">
                    <div className="outreach-dot bg-foreground text-primary-foreground">2</div>
                    <div>
                      <div className="outreach-name">Candidate · Design Lead</div>
                      <div className="outreach-role">FinTech · Amsterdam</div>
                    </div>
                  </div>
                  <div className="fit-badge fit-high">89%</div>
                </div>
                <div className="outreach-item">
                  <div className="outreach-left">
                    <div className="outreach-dot bg-purple-600 text-primary-foreground">3</div>
                    <div>
                      <div className="outreach-name">Candidate · Senior IC</div>
                      <div className="outreach-role">B2B SaaS · remote</div>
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
