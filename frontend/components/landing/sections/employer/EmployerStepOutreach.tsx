import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../../data/employerLandingData';
import CardTopbar from '@/components/shared/landing/CardTopbar';

export default function EmployerStepOutreach() {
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
          <h3 className="landing-h3">3. Engineering your next hire</h3>
          <p className="landing-body-sm max-w-[440px]">
            Trajectry doesn&apos;t just collect applicants. It identifies candidates whose trajectory fits your role best — and connects you directly with them, confidentially.
          </p>
        </motion.div>

        <motion.div
          className="step-card"
          initial={{ opacity: 0, x: 20 }}
          whileInView={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          viewport={{ once: true, margin: '-80px' }}
        >
          <CardTopbar label="Hiring planner" />
          <div className="card-body">
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-active" />
                <div>
                  <div className="strategy-title">Market-aware sourcing</div>
                  <div className="strategy-desc">Tracks talent signals &amp; availability</div>
                </div>
              </div>
              <div className="status-badge status-active">Active</div>
            </div>
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-active" />
                <div>
                  <div className="strategy-title">Requirement modelling</div>
                  <div className="strategy-desc">What the role needs, not just a title</div>
                </div>
              </div>
              <div className="status-badge status-active">Active</div>
            </div>
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-active" />
                <div>
                  <div className="strategy-title">Direct candidate intros</div>
                  <div className="strategy-desc">Connect with talent who can say yes</div>
                </div>
              </div>
              <div className="status-badge status-active">Active</div>
            </div>
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-queued" />
                <div>
                  <div className="strategy-title">Reasoning-backed matches</div>
                  <div className="strategy-desc">Every intro explains the fit logic</div>
                </div>
              </div>
              <div className="status-badge status-queued">Queued</div>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
