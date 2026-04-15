import React from 'react';
import { motion } from 'framer-motion';
import { ArrowUpIcon } from '../icons/LandingIcons';

export default function ShowcaseBand() {
  return (
    <section
      className="flex justify-center"
      style={{
        background: '#F4FBFF',
        padding: '60px 24px 80px',
      }}
    >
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
            <a href="#">Pipeline</a>
            <a href="#">Matches</a>
            <a href="#" className="signup-btn">Sign up</a>
          </div>
        </div>
        <div className="showcase-body">
          <h4>How can I help?</h4>
          <p>Start by uploading your CV or telling Akira about your career goals.</p>
          <div className="showcase-input">
            <span>Tell Akira about your career...</span>
            <div className="send-dot">
              <ArrowUpIcon />
            </div>
          </div>
          <div className="showcase-prompts">
            <span>Find me product roles in Amsterdam</span>
            <span>What companies match my trajectory?</span>
            <span>Show my outreach queue</span>
          </div>
        </div>
      </motion.div>
    </section>
  );
}
