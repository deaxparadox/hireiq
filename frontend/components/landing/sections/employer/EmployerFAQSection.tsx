'use client';

import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Button } from '@/components/ui/button';
import { fadeIn, EMPLOYER_FAQ_ITEMS } from '../../data/employerLandingData';

function FAQItem({ item, index }: { item: typeof EMPLOYER_FAQ_ITEMS[0]; index: number }) {
  const [open, setOpen] = useState(false);
  const answerId = `employer-faq-answer-${index}`;
  return (
    <div className={`faq-item ${open ? 'open' : ''}`}>
      <Button
        variant="ghost"
        className="faq-q h-auto"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-controls={answerId}
      >
        {item.q}
        <span aria-hidden="true">+</span>
      </Button>
      <div className="faq-answer" id={answerId}>
        <p>{item.a}</p>
      </div>
    </div>
  );
}

export default function EmployerFAQSection() {
  return (
    <section className="landing-section-faq" id="faq">
      <div className="landing-container grid grid-cols-1 md:grid-cols-[1fr_1.5fr] gap-8 md:gap-20 items-start">
        <motion.h2
          className="landing-h3"
          initial="hidden"
          whileInView="visible"
          variants={fadeIn}
          transition={{ duration: 0.6 }}
          viewport={{ once: true }}
        >
          Frequently asked questions
        </motion.h2>
        <div>
          {EMPLOYER_FAQ_ITEMS.map((item, i) => (
            <FAQItem key={i} item={item} index={i} />
          ))}
        </div>
      </div>
    </section>
  );
}
