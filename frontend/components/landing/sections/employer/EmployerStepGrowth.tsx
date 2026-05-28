import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import { fadeIn } from '../../data/employerLandingData';

export default function EmployerStepGrowth() {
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
        4. From First Intro to Signed Hire
      </h3>
      <p className="landing-body-center mb-10">
        Trajectry isn&apos;t just about sourcing. It&apos;s a full-lifecycle tool to track candidates, manage outreach, and log interview progress all the way to a signed offer.
      </p>
      <Link href="/employer/auth/signup" className="landing-btn-primary">
        Start hiring
      </Link>
    </motion.div>
  );
}
