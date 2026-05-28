import React from 'react';
import { motion } from 'framer-motion';
import { ArrowUpIcon } from '@/components/shared/landing/LandingIcons';

export default function EmployerShowcaseBand() {
  return (
    <section className="landing-section-showcase">
      <motion.div
        className="showcase-card"
        initial={{ opacity: 0, y: 30 }}
        whileInView={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        viewport={{ once: true, margin: '-80px' }}
      >
        <div className="showcase-header">
          <div className="showcase-logo">T</div>
          <div className="showcase-brand">Trajectry</div>
          <div className="showcase-nav">
            <a href="#">Dashboard</a>
            <a href="#">Roles</a>
            <a href="#">Candidates</a>
            <a href="#" className="signup-btn">Sign up</a>
          </div>
        </div>
        <div className="showcase-body">
          <h4>Who are you hiring?</h4>
          <p>Start by creating a role or telling Arika about the candidate you need.</p>
          <div className="showcase-input">
            <span>Tell Arika about the role...</span>
            <div className="send-dot">
              <ArrowUpIcon />
            </div>
          </div>
          <div className="showcase-prompts">
            <span>Find me senior designers in Amsterdam</span>
            <span>What candidates match this role?</span>
            <span>Show my candidate pipeline</span>
          </div>
        </div>
      </motion.div>
    </section>
  );
}
