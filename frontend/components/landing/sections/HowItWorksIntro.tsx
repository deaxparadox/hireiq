import React from 'react';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function HowItWorksIntro() {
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
          The easiest way to launch<br />your next move
        </h2>
        <p className="landing-body-center">
          Upload your profile, let Akira read your signals, and get matched to companies that actually fit — all in one platform.
        </p>
      </motion.div>
    </div>
  );
}
