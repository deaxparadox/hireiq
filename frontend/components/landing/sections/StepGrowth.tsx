import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../data/landingData';

export default function StepGrowth() {
  return (
    <motion.div
      className="landing-section-growth"
      initial="hidden"
      whileInView="visible"
      variants={fadeIn}
      transition={{ duration: 0.6 }}
      viewport={{ once: true, margin: '-80px' }}
    >
      <h3 className="landing-h3 mb-3.5">
        4. From First Look to Signed Offer
      </h3>
      <p className="landing-body-center mb-10">
        Trajectry isn&apos;t just about discovery. It&apos;s a full-lifecycle tool to track your target companies, manage outreach, and log interview progress.
      </p>
      <Link href="/app" className="landing-btn-primary">
        Start your journey
      </Link>
    </motion.div>
  );
}
