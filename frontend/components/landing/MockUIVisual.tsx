'use client';

import { useState, useEffect } from 'react';
import { Sparkles, MapPin, Users } from 'lucide-react';

const EXAMPLE_QUERIES = [
  'Show me fintech companies in Amsterdam',
  'Companies with remote PM roles',
  'AI startups hiring in Europe',
  'Series B companies in healthtech',
];

export default function MockUIVisual() {
  const [displayText, setDisplayText] = useState('');
  const [queryIndex, setQueryIndex] = useState(0);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    const currentQuery = EXAMPLE_QUERIES[queryIndex];
    let timeout: NodeJS.Timeout;

    if (!isDeleting) {
      if (displayText.length < currentQuery.length) {
        // Typing — 50ms base + small random variance
        const variance = Math.random() * 30;
        timeout = setTimeout(() => {
          setDisplayText(currentQuery.slice(0, displayText.length + 1));
        }, 50 + variance);
      } else {
        // Pause at end before deleting
        timeout = setTimeout(() => setIsDeleting(true), 2500);
      }
    } else {
      if (displayText.length > 0) {
        // Deleting — 25ms per char
        timeout = setTimeout(() => {
          setDisplayText(displayText.slice(0, -1));
        }, 25);
      } else {
        setIsDeleting(false);
        setQueryIndex((prev) => (prev + 1) % EXAMPLE_QUERIES.length);
      }
    }

    return () => clearTimeout(timeout);
  }, [displayText, isDeleting, queryIndex]);

  return (
    <div className="relative">
      {/* Decorative gradient background */}
      <div className="absolute inset-0 bg-gradient-to-br from-accent/5 via-transparent to-emerald-500/5 rounded-3xl blur-3xl"></div>

      {/* Main mockup container — perspective tilt + glassmorphism */}
      <div
        className="relative rounded-2xl overflow-hidden"
        style={{
          transform: 'rotateY(-3deg) rotateX(1deg)',
          transformStyle: 'preserve-3d',
          background: 'rgba(255, 255, 255, 0.85)',
          backdropFilter: 'blur(12px)',
          border: '1px solid rgba(255, 255, 255, 0.5)',
          boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 20px 50px -12px rgba(0, 0, 0, 0.12), 0 0 0 1px rgba(0, 0, 0, 0.03)',
        }}
      >
        <div className="grid grid-cols-2">
          {/* Left Panel: Chat Interface */}
          <div className="p-6 bg-gradient-to-br from-gray-50 to-white border-r border-gray-200">
            <div className="flex items-center gap-2 mb-6 pb-4 border-b border-gray-200 stagger-item animate-stagger-1">
              <div className="w-8 h-8 rounded-full bg-accent flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-white" />
              </div>
              <span className="font-semibold text-text-primary">Akira</span>
              <span className="ml-auto text-xs text-emerald-600 bg-emerald-50 px-2 py-1 rounded-full">Online</span>
            </div>

            {/* User message — typewriter */}
            <div className="mb-4 stagger-item animate-stagger-1">
              <div className="ml-auto max-w-[85%] bg-accent text-white px-4 py-2.5 rounded-2xl rounded-tr-sm text-sm min-h-[40px] flex items-center">
                <span>{displayText}</span>
                <span className="inline-block w-[2px] h-4 bg-white/70 ml-0.5 animate-pulse"></span>
              </div>
              <div className="text-xs text-gray-400 text-right mt-1">Just now</div>
            </div>

            {/* AI response */}
            <div className="mb-4 stagger-item animate-stagger-2">
              <div className="max-w-[90%] bg-gray-100 text-text-primary px-4 py-2.5 rounded-2xl rounded-tl-sm text-sm">
                Found 12 companies that match your profile. Check the panel on the right &rarr;
              </div>
              <div className="text-xs text-gray-400 mt-1">Just now</div>
            </div>

            {/* Typing indicator */}
            <div className="flex items-center gap-2 text-xs text-gray-400 stagger-item animate-stagger-3">
              <div className="flex gap-1">
                <span className="w-2 h-2 rounded-full bg-accent animate-bounce"></span>
                <span className="w-2 h-2 rounded-full bg-accent animate-bounce delay-100"></span>
                <span className="w-2 h-2 rounded-full bg-accent animate-bounce delay-200"></span>
              </div>
              <span>Analyzing your preferences...</span>
            </div>
          </div>

          {/* Right Panel: Company List */}
          <div className="p-6 bg-white">
            <div className="flex items-center justify-between mb-4 pb-3 border-b border-gray-200 stagger-item animate-stagger-1">
              <h3 className="font-semibold text-text-primary text-sm">Companies (12)</h3>
              <button className="text-xs text-accent hover:text-accent-hover font-medium">View All</button>
            </div>

            {/* Company Card 1 */}
            <div className="mb-3 p-3 border border-gray-200 rounded-xl cursor-pointer stagger-item animate-stagger-2 hover:border-accent/30 hover:-translate-y-px transition-all duration-200" style={{ boxShadow: 'none' }} onMouseEnter={(e) => { e.currentTarget.style.boxShadow = '0 4px 12px rgba(0,0,0,0.08)'; }} onMouseLeave={(e) => { e.currentTarget.style.boxShadow = 'none'; }}>
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-blue-600 flex items-center justify-center text-white font-bold text-sm">
                  A
                </div>
                <div className="flex-1 min-w-0">
                  <h4 className="font-semibold text-text-primary text-sm mb-1">Adyen</h4>
                  <div className="flex items-center gap-2 text-xs text-gray-500 mb-2">
                    <MapPin className="w-3 h-3" />
                    <span>Amsterdam</span>
                    <span>&bull;</span>
                    <Users className="w-3 h-3" />
                    <span>3,000+ employees</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="text-xs bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full">98% match</span>
                    <span className="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded-full">Hiring</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Company Card 2 */}
            <div className="mb-3 p-3 border border-gray-200 rounded-xl cursor-pointer stagger-item animate-stagger-2 hover:border-accent/30 hover:-translate-y-px transition-all duration-200" style={{ boxShadow: 'none' }} onMouseEnter={(e) => { e.currentTarget.style.boxShadow = '0 4px 12px rgba(0,0,0,0.08)'; }} onMouseLeave={(e) => { e.currentTarget.style.boxShadow = 'none'; }}>
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-violet-500 to-violet-600 flex items-center justify-center text-white font-bold text-sm">
                  M
                </div>
                <div className="flex-1 min-w-0">
                  <h4 className="font-semibold text-text-primary text-sm mb-1">Mollie</h4>
                  <div className="flex items-center gap-2 text-xs text-gray-500 mb-2">
                    <MapPin className="w-3 h-3" />
                    <span>Amsterdam</span>
                    <span>&bull;</span>
                    <Users className="w-3 h-3" />
                    <span>500-1000</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="text-xs bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full">95% match</span>
                    <span className="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded-full">8 roles</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Company Card 3 */}
            <div className="p-3 border border-gray-200 rounded-xl cursor-pointer stagger-item animate-stagger-3 hover:border-accent/30 hover:-translate-y-px transition-all duration-200" style={{ boxShadow: 'none' }} onMouseEnter={(e) => { e.currentTarget.style.boxShadow = '0 4px 12px rgba(0,0,0,0.08)'; }} onMouseLeave={(e) => { e.currentTarget.style.boxShadow = 'none'; }}>
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-emerald-500 to-emerald-600 flex items-center justify-center text-white font-bold text-sm">
                  B
                </div>
                <div className="flex-1 min-w-0">
                  <h4 className="font-semibold text-text-primary text-sm mb-1">Bunq</h4>
                  <div className="flex items-center gap-2 text-xs text-gray-500 mb-2">
                    <MapPin className="w-3 h-3" />
                    <span>Amsterdam</span>
                    <span>&bull;</span>
                    <Users className="w-3 h-3" />
                    <span>300-500</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="text-xs bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full">92% match</span>
                    <span className="text-xs bg-amber-50 text-amber-700 px-2 py-0.5 rounded-full">Series B</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Ground shadow — soft blurred ellipse underneath for floating effect */}
      <div
        className="mx-auto mt-4"
        style={{
          width: '80%',
          height: '24px',
          background: 'radial-gradient(ellipse at center, rgba(0,0,0,0.08) 0%, transparent 70%)',
          borderRadius: '50%',
          filter: 'blur(4px)',
        }}
      ></div>

      {/* Floating accent elements */}
      <div className="absolute -top-4 -right-4 w-24 h-24 bg-accent/10 rounded-full blur-2xl"></div>
      <div className="absolute -bottom-4 -left-4 w-32 h-32 bg-emerald-500/10 rounded-full blur-2xl"></div>
    </div>
  );
}
