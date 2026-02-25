'use client';

import { ArrowRight } from 'lucide-react';
import Link from 'next/link';

export default function FinalCTASection() {
  return (
    <section className="py-9 bg-gradient-to-br from-accent to-accent-hover">
      <div className="container mx-auto px-6">
        {/* Main CTA */}
        <div className="text-center mb-20">
          <h2 className="text-4xl md:text-6xl font-bold text-white mb-6" style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}>
            Ready to Find Your Next Role?
          </h2>
          <p className="text-xl text-white/90 mb-8 max-w-2xl mx-auto">
            Join hundreds of professionals who stopped spraying resumes and started having targeted conversations.
          </p>
          <Link
            href="/app"
            className="inline-flex items-center gap-2 px-10 py-2.5 bg-white text-accent rounded-lg font-bold text-lg hover:shadow-2xl transition-all duration-300 hover:scale-105"
          >
            Start Free Now <ArrowRight className="w-5 h-5" />
          </Link>
          <p className="text-white/80 text-sm mt-4">
            No credit card required · Setup in 2 minutes
          </p>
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
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Features</a></li>
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Pricing</a></li>
                <li><a href="#demo" className="text-black hover:text-blue-800 transition-colors">Demo</a></li>
                <li><a href="/auth/login" className="text-black hover:text-blue-800 transition-colors">Login</a></li>
              </ul>
            </div>

            {/* Company Links */}
            <div>
              <h4 className="text-white font-semibold mb-4">Company</h4>
              <ul className="space-y-2 text-sm">
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">About</a></li>
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Blog</a></li>
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Careers</a></li>
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Contact</a></li>
              </ul>
            </div>

            {/* Legal Links */}
            <div>
              <h4 className="text-white font-semibold mb-4">Legal</h4>
              <ul className="space-y-2 text-sm">
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Privacy Policy</a></li>
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Terms of Service</a></li>
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">Cookie Policy</a></li>
                <li><a href="#" className="text-black hover:text-blue-800 transition-colors">GDPR</a></li>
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
