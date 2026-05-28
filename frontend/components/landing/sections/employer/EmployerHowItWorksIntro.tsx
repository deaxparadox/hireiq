import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../../data/employerLandingData';

export default function EmployerHowItWorksIntro() {
  return (
    <div className="landing-section-intro" id="how">
      <motion.div
        initial="hidden"
        whileInView="visible"
        variants={fadeIn}
        transition={{ duration: 0.6 }}
        viewport={{ once: true, margin: '-80px' }}
      >
        <span className="landing-badge mb-7 inline-block">
          How it works
        </span>
        <h2 className="landing-h2-lg mb-4.5">
          The fastest way to fill<br />your next role
        </h2>
        <p className="landing-body-center">
          Define a role, let Arika understand your requirements, and get matched with candidates who actually fit — all in one platform.
        </p>
      </motion.div>
    </div>
  );
}
