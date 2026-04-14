'use client';

import React from 'react';
import { usePathname } from 'next/navigation';
import { AnimatePresence, motion } from 'framer-motion';

/**
 * Page transition wrapper for /app/* routes.
 *
 * Wraps children in AnimatePresence + motion.div keyed on the current
 * pathname so route changes trigger a brief opacity + translate fade.
 *
 * Kept short (220ms) and subtle so it polishes navigation without making
 * it feel sluggish. `mode="wait"` ensures old route fully exits before the
 * new one enters -- avoids overlapping content during the swap.
 */
export default function PageTransition({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={pathname}
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -4 }}
        transition={{ duration: 0.22, ease: 'easeOut' }}
        className="flex flex-1 flex-col min-h-0 min-w-0 overflow-hidden"
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}
