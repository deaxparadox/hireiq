'use client';

import { useState } from 'react';
import { ArrowRight, Mail } from 'lucide-react';
import Link from 'next/link';

export default function FinalCTASection() {
  const [email, setEmail] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    // TODO: Connect to waitlist endpoint when implemented
    console.log('Email submitted:', email);
    setSubmitted(true);
    setEmail('');

    // Reset after 3 seconds
    setTimeout(() => setSubmitted(false), 3000);
  };

  return (
    <section className="py-24 bg-gradient-to-br from-accent to-accent-hover">
      <div className="container mx-auto px-6">
        {/* Main CTA */}
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-6xl font-bold text-white mb-6" style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}>
            Ready to Find Your Next Role?
          </h2>
          <p className="text-xl text-white/90 mb-8 max-w-2xl mx-auto">
            Join hundreds of professionals who stopped spraying resumes and started having targeted conversations.
          </p>
          <Link
            href="/app"
            className="inline-flex items-center gap-2 px-10 py-5 bg-white text-accent rounded-lg font-bold text-lg hover:shadow-2xl transition-all duration-300 hover:scale-105"
          >
            Start Free Now <ArrowRight className="w-5 h-5" />
          </Link>
          <p className="text-white/80 text-sm mt-4">
            No credit card required · Setup in 2 minutes
          </p>
        </div>

        {/* Email Signup Form */}
        <div className="max-w-md mx-auto mb-20">
          <p className="text-white/90 text-center mb-4 font-medium">
            Or get notified when we launch Pro features
          </p>
          <form onSubmit={handleSubmit} className="flex gap-3">
            <div className="flex-1 relative">
              <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="email"
                placeholder="your.email@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="w-full pl-12 pr-4 py-3 rounded-lg border-2 border-white/20 bg-white/10 text-white placeholder-white/60 focus:outline-none focus:border-white/40 transition-all"
              />
            </div>
            <button
              type="submit"
              className="px-6 py-3 bg-white text-accent rounded-lg font-semibold hover:shadow-xl transition-all duration-300 whitespace-nowrap"
            >
              {submitted ? 'Subscribed!' : 'Notify Me'}
            </button>
          </form>
        </div>

        {/* Footer */}
        <div className="border-t border-white/20 pt-12">
          <div className="grid md:grid-cols-4 gap-8 mb-8">
            {/* Brand */}
            <div>
              <h3 className="text-white font-bold text-lg mb-4">InterestInk</h3>
              <p className="text-white/70 text-sm">
                AI-powered career discovery for mid-career professionals.
              </p>
            </div>

            {/* Product Links */}
            <div>
              <h4 className="text-white font-semibold mb-4">Product</h4>
              <ul className="space-y-2 text-sm">
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Features</a></li>
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Pricing</a></li>
                <li><a href="#demo" className="text-white/70 hover:text-white transition-colors">Demo</a></li>
                <li><a href="/auth/login" className="text-white/70 hover:text-white transition-colors">Login</a></li>
              </ul>
            </div>

            {/* Company Links */}
            <div>
              <h4 className="text-white font-semibold mb-4">Company</h4>
              <ul className="space-y-2 text-sm">
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">About</a></li>
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Blog</a></li>
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Careers</a></li>
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Contact</a></li>
              </ul>
            </div>

            {/* Legal Links */}
            <div>
              <h4 className="text-white font-semibold mb-4">Legal</h4>
              <ul className="space-y-2 text-sm">
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Privacy Policy</a></li>
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Terms of Service</a></li>
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">Cookie Policy</a></li>
                <li><a href="#" className="text-white/70 hover:text-white transition-colors">GDPR</a></li>
              </ul>
            </div>
          </div>

          {/* Copyright */}
          <div className="text-center pt-8 border-t border-white/20">
            <p className="text-white/60 text-sm">
              © {new Date().getFullYear()} InterestInk. All rights reserved.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
