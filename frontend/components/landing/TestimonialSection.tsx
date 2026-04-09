'use client';

import React from 'react';
import Image from 'next/image';
import { motion } from 'framer-motion';

export default function TestimonialSection() {
  return (
    <section className="relative z-20 px-[var(--landing-pad)] pointer-events-none !border-t-0">
      <div className="max-w-7xl mx-auto -mt-10 -mb-30">
        <motion.div 
          whileHover={{ scale: 1.01, borderColor: 'rgba(0,0,0,0.1)' }}
          className="relative aspect-[21/11] md:aspect-[4.2/1] rounded-[40px] overflow-hidden border border-transparent transition-all duration-500 shadow-[0_40px_100px_rgba(0,0,0,0.15)] group cursor-default pointer-events-auto"
        >
          {/* Background Image with Overlay */}
          <div className="absolute inset-0">
            <Image 
              src="/landing/Home page image.jpg" 
              alt="Testimonial background" 
              fill 
              className="object-cover transition-transform"
              priority
            />
            {/* Darker gradient overlay for text readability */}
            <div className="absolute inset-0" />
          </div>

          <div className="relative h-full flex flex-col justify-center items-center p-6 md:px-16 md:py-8 text-white drop-shadow-lg">
            <div className="max-w-4xl space-y-4 text-center">
              <h3 className="text-xl md:text-4xl lg:text-[44px] font-[600] leading-[1.4] text-balance" style={{ fontFamily: 'var(--font-family-serif)', letterSpacing: '-0.02em' }}>
                Engineering your next move. Trajectry replaces static job boards with a strategic agent that understands your edge and identifies your highest-value trajectory.
              </h3>
            </div>
          </div>

          {/* Animated Border/Glow effect on hover */}
          <div className="absolute inset-0 border-[1.5px] border-white/0 group-hover:border-white/20 rounded-[40px] transition-colors duration-500 pointer-events-none" />
        </motion.div>
      </div>
    </section>
  );
}
