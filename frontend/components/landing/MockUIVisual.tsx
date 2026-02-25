'use client';

import { useState, useEffect } from 'react';
import { Sparkles, MapPin, Users, Send } from 'lucide-react';

const EXAMPLE_QUERIES = [
  'Show me fintech companies in Amsterdam',
  'Companies with remote PM roles',
  'AI startups hiring in Europe',
  'Series B companies in healthtech',
];

const MOCK_COMPANIES = [
  { name: 'Adyen', initial: 'A', location: 'Amsterdam', size: '3,000+ employees', match: '98%', tag: 'Hiring', tagVariant: 'blue', gradient: 'from-blue-500 to-blue-600' },
  { name: 'Mollie', initial: 'M', location: 'Amsterdam', size: '500-1000', match: '95%', tag: '8 roles', tagVariant: 'blue', gradient: 'from-violet-500 to-violet-600' },
  { name: 'Bunq', initial: 'B', location: 'Amsterdam', size: '300-500', match: '92%', tag: 'Series B', tagVariant: 'amber', gradient: 'from-emerald-500 to-emerald-600' },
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
        const variance = Math.random() * 30;
        timeout = setTimeout(() => {
          setDisplayText(currentQuery.slice(0, displayText.length + 1));
        }, 50 + variance);
      } else {
        timeout = setTimeout(() => setIsDeleting(true), 2500);
      }
    } else {
      if (displayText.length > 0) {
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
    <div className="relative w-full max-w-4xl mx-auto">
      <div className="absolute inset-0 bg-gradient-to-br from-accent/8 via-transparent to-emerald-500/8 rounded-3xl blur-3xl scale-105" aria-hidden />

      <div
        className="relative rounded-2xl overflow-hidden will-change-transform"
        style={{
          transform: 'rotateY(-4deg) rotateX(2deg)',
          transformStyle: 'preserve-3d',
          boxShadow:
            '0 0 0 1px rgba(0,0,0,0.04), 0 2px 4px rgba(0,0,0,0.04), 0 12px 24px -8px rgba(0,0,0,0.12), 0 24px 48px -16px rgba(0,0,0,0.08)',
        }}
      >
        <div className="flex items-center gap-2 px-4 py-2.5 bg-[rgba(248,250,252,0.95)] border-b border-gray-200/80 backdrop-blur-sm">
          <div className="flex gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-gray-300" />
            <span className="w-2.5 h-2.5 rounded-full bg-gray-300" />
            <span className="w-2.5 h-2.5 rounded-full bg-gray-300" />
          </div>
          <div className="flex-1 flex justify-center">
            <span className="text-[11px] text-gray-400 font-medium">app.interestink.com</span>
          </div>
          <div className="w-10" />
        </div>

        <div
          className="grid grid-cols-2 min-h-[320px]"
          style={{
            background: 'linear-gradient(165deg, rgba(255,255,255,0.92) 0%, rgba(249,250,251,0.95) 100%)',
            border: '1px solid rgba(255,255,255,0.8)',
            boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.9)',
          }}
        >
          <div className="flex flex-col p-5 border-r border-gray-200/90 bg-gradient-to-b from-gray-50/50 to-white">
            <header className="flex items-center gap-2.5 pb-4 mb-3 border-b border-gray-200/90">
              <div className="w-9 h-9 rounded-xl bg-accent flex items-center justify-center shadow-sm shadow-accent/20">
                <Sparkles className="w-4 h-4 text-white" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-[15px] text-gray-900 truncate">Akira</p>
                <p className="text-[11px] text-gray-500">Career advisor</p>
              </div>
              <span className="shrink-0 text-[10px] font-medium text-emerald-700 bg-emerald-50 px-2 py-1 rounded-md border border-emerald-100">
                Online
              </span>
            </header>

            <div className="flex-1 min-h-0 space-y-4 overflow-hidden">
              <div className="flex justify-end">
                <div className="max-w-[88%]">
                  <div className="bg-accent text-white px-4 py-2.5 rounded-2xl rounded-br-md text-[13px] leading-snug shadow-sm shadow-accent/25 min-h-[40px] flex items-center">
                    <span>{displayText}</span>
                    <span className="inline-block w-[2px] h-3.5 bg-white/80 ml-0.5 animate-pulse shrink-0" aria-hidden />
                  </div>
                  <p className="text-[10px] text-gray-400 text-right mt-1">Just now</p>
                </div>
              </div>

              <div className="flex justify-start">
                <div className="max-w-[88%]">
                  <div className="bg-white text-gray-800 px-4 py-2.5 rounded-2xl rounded-bl-md text-[13px] leading-snug border border-gray-100 shadow-sm">
                    Found 12 companies that match your profile. Check the panel on the right →
                  </div>
                  <p className="text-[10px] text-gray-400 mt-1">Just now</p>
                </div>
              </div>

              <div className="flex items-center gap-2 text-[11px] text-gray-500">
                <div className="flex gap-0.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-accent animate-bounce [animation-delay:0ms]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-accent animate-bounce [animation-delay:80ms]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-accent animate-bounce [animation-delay:160ms]" />
                </div>
                <span>Akira is analyzing your preferences...</span>
              </div>
            </div>

            <div className="mt-4 pt-3 border-t border-gray-200/90">
              <div className="flex items-center gap-2 rounded-xl border border-gray-200 bg-white px-3 py-2 shadow-sm">
                <input
                  type="text"
                  readOnly
                  placeholder="Ask for companies..."
                  className="flex-1 min-w-0 bg-transparent text-[13px] text-gray-500 placeholder:text-gray-400 outline-none"
                  aria-hidden
                />
                <button
                  type="button"
                  className="shrink-0 w-8 h-8 rounded-lg bg-accent flex items-center justify-center text-white shadow-sm hover:opacity-90 transition-opacity"
                  aria-label="Send"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>

          <div className="flex flex-col p-5 bg-white">
            <header className="flex items-center justify-between pb-3 mb-3 border-b border-gray-200/90">
              <h3 className="font-semibold text-[15px] text-gray-900">Companies</h3>
              <span className="text-[11px] text-gray-500 font-medium bg-gray-100 px-2 py-1 rounded-md">12 results</span>
            </header>

            <div className="flex-1 min-h-0 space-y-2.5 overflow-hidden">
              {MOCK_COMPANIES.map((company, i) => (
                <div
                  key={company.name}
                  className="group p-3 rounded-xl border border-gray-200/90 bg-gray-50/30 hover:bg-white hover:border-accent/25 hover:shadow-md hover:shadow-gray-200/80 transition-all duration-200 cursor-default"
                >
                  <div className="flex items-start gap-3">
                    <div
                      className={`w-11 h-11 rounded-xl bg-gradient-to-br ${company.gradient} flex items-center justify-center text-white font-semibold text-sm shadow-sm shrink-0`}
                    >
                      {company.initial}
                    </div>
                    <div className="flex-1 min-w-0">
                      <h4 className="font-semibold text-[14px] text-gray-900 mb-0.5 truncate">{company.name}</h4>
                      <div className="flex items-center gap-1.5 text-[11px] text-gray-500 mb-2">
                        <MapPin className="w-3 h-3 shrink-0 text-gray-400" />
                        <span>{company.location}</span>
                        <span className="text-gray-300">·</span>
                        <Users className="w-3 h-3 shrink-0 text-gray-400" />
                        <span>{company.size}</span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[10px] font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md border border-emerald-100">
                          {company.match} match
                        </span>
                        <span
                          className={`text-[10px] font-medium px-2 py-0.5 rounded-md border ${
                            company.tagVariant === 'blue'
                              ? 'text-blue-700 bg-blue-50 border-blue-100'
                              : 'text-amber-700 bg-amber-50 border-amber-100'
                          }`}
                        >
                          {company.tag}
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-3 pt-3 border-t border-gray-200/90">
              <button
                type="button"
                className="w-full py-2 text-[12px] font-medium text-accent hover:text-accent-hover transition-colors"
              >
                View all 12 companies →
              </button>
            </div>
          </div>
        </div>
      </div>

      <div
        className="mx-auto mt-5"
        style={{
          width: '75%',
          height: '20px',
          background: 'radial-gradient(ellipse 80% 50% at 50% 0%, rgba(0,0,0,0.06) 0%, transparent 72%)',
          borderRadius: '50%',
          filter: 'blur(6px)',
        }}
        aria-hidden
      />

      <div className="absolute -top-6 -right-6 w-28 h-28 bg-accent/10 rounded-full blur-2xl pointer-events-none" aria-hidden />
      <div className="absolute -bottom-6 -left-6 w-36 h-36 bg-emerald-400/10 rounded-full blur-2xl pointer-events-none" aria-hidden />
    </div>
  );
}
