'use client';

import { Check, Sparkles } from 'lucide-react';
import Link from 'next/link';

export default function PricingSection() {
  const freeFeatures = [
    'Unlimited AI conversations',
    'Company search and recommendations',
    'Recruiter matching',
    'Profile extraction and management',
    'Save and track companies',
    'Match score explanations',
  ];

  const proFeatures = [
    'Priority support',
    'Advanced filtering',
    'Bulk operations',
    'Email notifications',
    'Export to PDF/JSON',
    'API access',
  ];

  return (
    <section className="py-24 bg-white">
      <div className="container mx-auto px-6">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-text-primary mb-4" style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}>
            Simple Pricing
          </h2>
          <p className="text-xl text-text-secondary max-w-2xl mx-auto">
            Free while in beta. No credit card required.
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-8 max-w-4xl mx-auto">
          {/* Free Plan */}
          <div className="bg-white p-8 rounded-2xl border-2 border-accent/30 relative overflow-hidden group hover:shadow-2xl hover:-translate-y-0.5 transition-all duration-300">
            {/* Decorative gradient */}
            <div className="absolute inset-0 bg-gradient-to-br from-accent/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300"></div>

            <div className="relative z-10">
              {/* Badge */}
              <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-accent text-white mb-6">
                <Sparkles className="w-4 h-4" />
                <span className="text-sm font-semibold">Currently Free</span>
              </div>

              {/* Plan name */}
              <h3 className="text-3xl font-bold text-text-primary mb-2">
                Beta Access
              </h3>
              <p className="text-gray-600 mb-6">
                Full access while we build and improve
              </p>

              {/* Price */}
              <div className="mb-8">
                <div className="flex items-baseline gap-2">
                  <span className="text-5xl font-bold text-accent">$0</span>
                  <span className="text-gray-500">/month</span>
                </div>
                <p className="text-sm text-gray-500 mt-2">No credit card required</p>
              </div>

              {/* CTA */}
              <Link
                href="/auth/signup"
                className="block w-full text-center px-8 py-4 bg-accent text-white rounded-lg font-semibold hover:bg-accent-hover transition-all duration-300 shadow-lg hover:shadow-xl mb-8"
              >
                Start Free Now
              </Link>

              {/* Features */}
              <div className="space-y-3">
                <p className="text-sm font-semibold text-gray-700 mb-4">Everything you need:</p>
                {freeFeatures.map((feature) => (
                  <div key={feature} className="flex items-start gap-3">
                    <div className="flex-shrink-0 w-5 h-5 rounded-full bg-emerald-100 flex items-center justify-center mt-0.5">
                      <Check className="w-3 h-3 text-emerald-600" />
                    </div>
                    <span className="text-gray-700">{feature}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Pro Plan (Coming Soon) */}
          <div className="bg-gradient-to-br from-gray-50 to-white p-8 rounded-2xl border-2 border-gray-200 relative overflow-hidden opacity-75">
            {/* Coming soon badge */}
            <div className="absolute top-6 right-6 px-3 py-1 rounded-full bg-gray-200 text-gray-600 text-xs font-semibold">
              Coming Soon
            </div>

            <div className="relative z-10">
              {/* Plan name */}
              <h3 className="text-3xl font-bold text-text-primary mb-2 mt-12">
                Pro
              </h3>
              <p className="text-gray-600 mb-6">
                Advanced features for power users
              </p>

              {/* Price */}
              <div className="mb-8">
                <div className="flex items-baseline gap-2">
                  <span className="text-5xl font-bold text-gray-400">$29</span>
                  <span className="text-gray-400">/month</span>
                </div>
                <p className="text-sm text-gray-500 mt-2">When we launch Pro</p>
              </div>

              {/* CTA */}
              <button
                disabled
                className="block w-full text-center px-8 py-4 bg-gray-200 text-gray-500 rounded-lg font-semibold cursor-not-allowed mb-8"
              >
                Coming Soon
              </button>

              {/* Features */}
              <div className="space-y-3">
                <p className="text-sm font-semibold text-gray-700 mb-4">Everything in Free, plus:</p>
                {proFeatures.map((feature) => (
                  <div key={feature} className="flex items-start gap-3">
                    <div className="flex-shrink-0 w-5 h-5 rounded-full bg-gray-200 flex items-center justify-center mt-0.5">
                      <Check className="w-3 h-3 text-gray-500" />
                    </div>
                    <span className="text-gray-600">{feature}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Bottom note */}
        <div className="mt-12 text-center">
          <p className="text-sm text-gray-600">
            Beta users will get lifetime discount when we launch Pro tier
          </p>
        </div>
      </div>
    </section>
  );
}
