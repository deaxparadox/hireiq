'use client';

import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { fadeIn, FAQ_ITEMS } from '../data/landingData';

function FAQItem({ item, index }: { item: typeof FAQ_ITEMS[0]; index: number }) {
  const [open, setOpen] = useState(false);
  const answerId = `faq-answer-${index}`;
  return (
    <div className={`faq-item ${open ? 'open' : ''}`}>
      <button
        className="faq-q"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-controls={answerId}
      >
        {item.q}
        <span aria-hidden="true">+</span>
      </button>
      <div className="faq-answer" id={answerId}>
        <p>{item.a}</p>
      </div>
    </div>
  );
}

export default function FAQSection() {
  return (
    <section id="faq" style={{ padding: '80px 0', borderTop: '1px solid var(--landing-border)' }}>
      <div
        className="grid grid-cols-1 md:grid-cols-[1fr_1.5fr] gap-8 md:gap-20 items-start mx-auto"
        style={{ maxWidth: 'var(--landing-max-width)', padding: '0 var(--landing-pad)' }}
      >
        <motion.h2
          style={{
            fontFamily: 'var(--landing-serif)',
            fontSize: 'clamp(28px, 3.2vw, 40px)',
            fontWeight: 400,
            lineHeight: 1.2,
          }}
          initial="hidden"
          whileInView="visible"
          variants={fadeIn}
          transition={{ duration: 0.6 }}
          viewport={{ once: true }}
        >
          Frequently asked questions
        </motion.h2>
        <div>
          {FAQ_ITEMS.map((item, i) => (
            <FAQItem key={i} item={item} index={i} />
          ))}
        </div>
      </div>
    </section>
  );
}
