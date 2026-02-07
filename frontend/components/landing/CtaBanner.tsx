'use client';

import Link from 'next/link';
import { ArrowRight } from 'lucide-react';

export default function CtaBanner() {
  return (
    <section className="py-24 bg-gradient-to-r from-accent to-accent-hover">
      <div className="container mx-auto px-6 max-w-[1200px]">
        <div className="text-center">
          <h2
            className="text-3xl md:text-5xl font-bold text-white mb-6"
            style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}
          >
            Ready to find your next opportunity?
          </h2>
          <p className="text-xl text-white/90 mb-8 max-w-2xl mx-auto">
            Join hundreds of professionals who stopped spraying resumes and started having targeted conversations.
          </p>
          <Link
            href="/app"
            className="inline-flex items-center justify-center gap-2 px-8 py-4
                     bg-white text-accent rounded-lg font-semibold text-lg
                     hover:shadow-xl transition-all duration-300 hover:scale-105"
          >
            Get Started Free <ArrowRight className="w-5 h-5" />
          </Link>
        </div>
      </div>
    </section>
  );
}
