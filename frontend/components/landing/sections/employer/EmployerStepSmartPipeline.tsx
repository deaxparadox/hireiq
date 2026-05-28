import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../../data/employerLandingData';
import { ArrowDownIcon } from '@/components/shared/landing/LandingIcons';
import CardTopbar from '@/components/shared/landing/CardTopbar';

export default function EmployerStepSmartPipeline() {
  return (
    <section className="landing-section-step">
      <div className="landing-container grid grid-cols-1 md:grid-cols-2 gap-9 md:gap-16 items-center">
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
              <div className="pipeline-stage-label">Role requirements</div>
              <div className="tag-row">
                <span className="landing-tag">Figma expert</span>
                <span className="landing-tag">5+ yrs B2B</span>
                <span className="landing-tag">Work permit</span>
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
                <span className="landing-tag structured">Senior → Lead</span>
                <span className="landing-tag structured">B2B SaaS · FinTech</span>
              </div>
            </div>
            <div className="pipeline-arrow">
              <ArrowDownIcon />
            </div>
            <div className="pipeline-stage">
              <div className="pipeline-stage-label">Precision candidates</div>
              <div className="match-list">
                <div className="match-item">
                  <div className="match-left">
                    <div className="match-icon bg-primary text-primary-foreground">1</div>
                    <div>
                      <div className="match-name">Candidate · Design Systems</div>
                      <div className="match-reason">Systems depth, scaling team</div>
                    </div>
                  </div>
                  <div className="match-score">94%</div>
                </div>
                <div className="match-item">
                  <div className="match-left">
                    <div className="match-icon bg-foreground text-primary-foreground">2</div>
                    <div>
                      <div className="match-name">Candidate · Design Lead</div>
                      <div className="match-reason">Fintech lead, location match</div>
                    </div>
                  </div>
                  <div className="match-score">89%</div>
                </div>
                <div className="match-item">
                  <div className="match-left">
                    <div className="match-icon bg-purple-600 text-primary-foreground">3</div>
                    <div>
                      <div className="match-name">Candidate · Senior IC</div>
                      <div className="match-reason">B2B SaaS, senior IC depth</div>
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
          <h3 className="landing-h3">
            2. We understand the role before we match candidates
          </h3>
          <p className="landing-body-sm max-w-[440px]">
            Most platforms match keywords on a CV. We model what the role actually needs — then reason about why a candidate fits.
          </p>
          <div className="step-bullets">
            <div className="step-bullet">
              <div className="step-bullet-num">1</div>
              <div>
                <h4>Requirements, not just keywords</h4>
                <p>Your role, context, and priorities form a structured brief.</p>
              </div>
            </div>
            <div className="step-bullet">
              <div className="step-bullet-num">2</div>
              <div>
                <h4>Structured understanding</h4>
                <p>Requirements map into a role model: must-haves, seniority, environment fit.</p>
              </div>
            </div>
            <div className="step-bullet">
              <div className="step-bullet-num">3</div>
              <div>
                <h4>Precision matching</h4>
                <p>Every candidate intro comes with an explanation — why this person, why now.</p>
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
