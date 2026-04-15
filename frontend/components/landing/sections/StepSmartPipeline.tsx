import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';
import { ArrowDownIcon } from '../icons/LandingIcons';
import CardTopbar from './CardTopbar';

export default function StepSmartPipeline() {
  return (
    <section style={{ padding: '60px 0' }}>
      <div
        className="grid grid-cols-1 md:grid-cols-2 gap-9 md:gap-16 items-center mx-auto"
        style={{ maxWidth: 'var(--landing-max-width)', padding: '0 var(--landing-pad)' }}
      >
        {/* Card first on md+ (order swapped) */}
        <motion.div
          className="step-card order-2 md:order-1"
          initial={{ opacity: 0, x: -20 }}
          whileInView={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          viewport={{ once: true, margin: '-80px' }}
        >
          <CardTopbar label="Decision graph" />
          <div className="pipeline-card-body">
            <div className="pipeline-stage">
              <div className="pipeline-stage-label">Raw signals</div>
              <div className="tag-row">
                <span className="landing-tag">Figma expert</span>
                <span className="landing-tag">5 yrs B2B</span>
                <span className="landing-tag">NL permit</span>
                <span className="landing-tag">Leadership</span>
                <span className="landing-tag">Design systems</span>
              </div>
            </div>
            <div className="pipeline-arrow">
              <ArrowDownIcon />
            </div>
            <div className="pipeline-stage">
              <div className="pipeline-stage-label">Structured understanding</div>
              <div className="tag-row">
                <span className="landing-tag structured">Design Systems + Strategy</span>
                <span className="landing-tag structured">IC → Lead trajectory</span>
                <span className="landing-tag structured">B2B SaaS · FinTech</span>
              </div>
            </div>
            <div className="pipeline-arrow">
              <ArrowDownIcon />
            </div>
            <div className="pipeline-stage">
              <div className="pipeline-stage-label">Precision matches</div>
              <div className="match-list">
                <div className="match-item">
                  <div className="match-left">
                    <div className="match-icon" style={{ background: '#1a73e8' }}>M</div>
                    <div>
                      <div className="match-name">Miro</div>
                      <div className="match-reason">Design systems role, scaling</div>
                    </div>
                  </div>
                  <div className="match-score">94%</div>
                </div>
                <div className="match-item">
                  <div className="match-left">
                    <div className="match-icon" style={{ background: '#111' }}>B</div>
                    <div>
                      <div className="match-name">Bunq</div>
                      <div className="match-reason">Design lead, fintech match</div>
                    </div>
                  </div>
                  <div className="match-score">89%</div>
                </div>
                <div className="match-item">
                  <div className="match-left">
                    <div className="match-icon" style={{ background: '#7C3AED' }}>M</div>
                    <div>
                      <div className="match-name">MessageBird</div>
                      <div className="match-reason">B2B SaaS, senior IC</div>
                    </div>
                  </div>
                  <div className="match-score">81%</div>
                </div>
              </div>
            </div>
          </div>
        </motion.div>

        <motion.div
          className="order-1 md:order-2"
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
            2. We understand you before we match you
          </h3>
          <p style={{ fontSize: '15px', color: 'var(--landing-text-muted)', lineHeight: 1.7, maxWidth: '440px' }}>
            Most platforms match keywords. We model career meaning — then reason about why a company needs you.
          </p>
          <div className="step-bullets">
            <div className="step-bullet">
              <div className="step-bullet-num">1</div>
              <div>
                <h4>Signals, not just keywords</h4>
                <p>Your experience, preferences, and intent form a unique signal profile.</p>
              </div>
            </div>
            <div className="step-bullet">
              <div className="step-bullet-num">2</div>
              <div>
                <h4>Structured understanding</h4>
                <p>Signals are mapped into a career model: domain strengths, growth vector, environment fit.</p>
              </div>
            </div>
            <div className="step-bullet">
              <div className="step-bullet-num">3</div>
              <div>
                <h4>Precision matching</h4>
                <p>Every match comes with an explanation — why this company, why now.</p>
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
