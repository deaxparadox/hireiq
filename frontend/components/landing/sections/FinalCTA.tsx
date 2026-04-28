import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function FinalCTA({ isAuthenticated }: { isAuthenticated: boolean }) {
  return (
    <section className="landing-cta-section">
      <motion.div
        initial="hidden"
        whileInView="visible"
        variants={fadeIn}
        transition={{ duration: 0.6 }}
        viewport={{ once: true, margin: '-80px' }}
      >
        <h2 className="landing-h2-lg mb-3.5">
          Precision-engineered<br />professional growth.
        </h2>
        <p className="landing-body-center mb-7">
          Stay ahead with continuous market monitoring and persistent support from your personally trained AI strategist.
        </p>
        <div className="flex justify-center gap-6 mb-9 flex-wrap">
          <div className="stat-card">
            <h3 className="flex items-center justify-center text-black">
              97{' '}
              <span id='percentage-symbol' className="text-sm inline-flex items-center leading-none align-middle self-center">%</span>
            </h3>
            <span>match accuracy</span>
          </div>

          <div className="stat-card">
            <h3 className="flex items-center justify-center text-black">
              5 <span id="x-symbol" className="text-sm">X</span>
            </h3>
            <span>faster offers</span>
          </div>
        </div>
        <Link
          href={isAuthenticated ? '/app' : '/auth/signup'}
          className="landing-btn-primary"
        >
          Get started
        </Link>
      </motion.div>
    </section>
  );
}
