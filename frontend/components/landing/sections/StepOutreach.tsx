import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';
import CardTopbar from '@/components/shared/landing/CardTopbar';

export default function StepOutreach() {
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
          <h3 className="landing-h3">3. Engineering your next move</h3>
          <p className="landing-body-sm max-w-[440px]">
            Trajectry doesn&apos;t just find open roles. It identifies companies where your trajectory has the highest impact — and positions you in front of the right decision-maker.
          </p>
        </motion.div>

        <motion.div
          className="step-card"
          initial={{ opacity: 0, x: 20 }}
          whileInView={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          viewport={{ once: true, margin: '-80px' }}
        >
          <CardTopbar label="Trajectory planner" />
          <div className="card-body">
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-active" />
                <div>
                  <div className="strategy-title">Market-aware matching</div>
                  <div className="strategy-desc">Tracks hiring signals &amp; team growth</div>
                </div>
              </div>
              <div className="status-badge status-active">Active</div>
            </div>
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-active" />
                <div>
                  <div className="strategy-title">Trajectory modelling</div>
                  <div className="strategy-desc">Where you&apos;re heading, not where you&apos;ve been</div>
                </div>
              </div>
              <div className="status-badge status-active">Active</div>
            </div>
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-active" />
                <div>
                  <div className="strategy-title">Decision-maker targeting</div>
                  <div className="strategy-desc">Outreach to the person who can say yes</div>
                </div>
              </div>
              <div className="status-badge status-active">Active</div>
            </div>
            <div className="strategy-row">
              <div className="strategy-left">
                <div className="strategy-dot strategy-dot-queued" />
                <div>
                  <div className="strategy-title">Reasoning-backed intros</div>
                  <div className="strategy-desc">Every intro explains the match logic</div>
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
