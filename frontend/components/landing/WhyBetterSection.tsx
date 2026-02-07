'use client';

import { Database, Brain, Shield, Zap } from 'lucide-react';

export default function WhyBetterSection() {
  const benefits = [
    {
      icon: Database,
      title: 'We own the data layer',
      description: 'Curated company, recruiter, and event intel you won\'t find on generic job boards. Fresh data updated daily, not quarterly.',
    },
    {
      icon: Brain,
      title: 'We own the reasoning',
      description: 'Custom algorithms explain why each match appears. Every recommendation includes a match score and detailed reasoning.',
    },
    {
      icon: Shield,
      title: 'Transparency first',
      description: 'No black box recommendations. See exactly why we suggest each company, what skills they value, and who\'s actively hiring.',
    },
    {
      icon: Zap,
      title: 'Always current',
      description: 'Real-time job counts, recent hiring activity, and active recruiter contacts. Not stale listings from months ago.',
    },
  ];

  return (
    <section className="py-24 bg-gradient-to-br from-gray-50 to-white">
      <div className="container mx-auto px-6">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-text-primary mb-4" style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}>
            Why We're Different
          </h2>
          <p className="text-xl text-text-secondary max-w-3xl mx-auto">
            We own the data. We own the reasoning. You own the results.
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-8 max-w-5xl mx-auto">
          {benefits.map((benefit) => (
            <div
              key={benefit.title}
              className="flex gap-6 p-8 bg-white rounded-2xl border-2 border-gray-100 hover:border-accent/30 transition-all duration-300 hover:shadow-xl hover:-translate-y-0.5 group"
            >
              {/* Icon */}
              <div className="flex-shrink-0">
                <div className="w-14 h-14 rounded-xl bg-gradient-to-br from-accent to-accent-hover flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                  <benefit.icon className="w-7 h-7 text-white" />
                </div>
              </div>

              {/* Content */}
              <div>
                <h3 className="text-xl font-bold text-text-primary mb-3">
                  {benefit.title}
                </h3>
                <p className="text-base text-gray-600 leading-relaxed">
                  {benefit.description}
                </p>
              </div>
            </div>
          ))}
        </div>

        {/* Bottom CTA */}
        <div className="mt-16 text-center">
          <p className="text-lg text-text-secondary mb-6">
            Stop wasting time on job boards that don't understand your goals
          </p>
          <a
            href="/auth/signup"
            className="inline-flex items-center gap-2 px-8 py-4 bg-accent text-white rounded-lg font-semibold text-lg hover:bg-accent-hover transition-all duration-300 shadow-lg hover:shadow-xl"
          >
            Try it free
          </a>
        </div>
      </div>
    </section>
  );
}
