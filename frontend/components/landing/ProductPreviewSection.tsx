'use client';

import { MessageSquare, Grid3x3, Kanban } from 'lucide-react';

export default function ProductPreviewSection() {
  const features = [
    {
      icon: MessageSquare,
      title: 'Conversational AI',
      description: 'Natural language search that understands your career goals',
      preview: (
        <div className="bg-gradient-to-br from-blue-50 to-white p-6 rounded-xl border-2 border-blue-100">
          <div className="space-y-4">
            <div className="bg-white p-3 rounded-lg shadow-sm border border-blue-100">
              <p className="text-sm text-[var(--color-text-secondary)]">Show me fintech companies in Amsterdam hiring senior engineers</p>
            </div>
            <div className="bg-blue-500 text-white p-3 rounded-lg ml-8">
              <p className="text-sm">Found 12 companies matching your criteria. I see you have 5 years in backend development—I've ranked them by tech stack match.</p>
            </div>
            <div className="flex items-center gap-2 text-xs text-[var(--color-text-muted)]">
              <div className="w-2 h-2 rounded-full bg-blue-500 animate-pulse"></div>
              <span>Analyzing your profile...</span>
            </div>
          </div>
        </div>
      ),
    },
    {
      icon: Grid3x3,
      title: 'Explore Companies',
      description: 'Filterable list with match scores, job counts, and reasoning',
      preview: (
        <div className="bg-gradient-to-br from-violet-50 to-white p-6 rounded-xl border-2 border-violet-100">
          <div className="space-y-3">
            <div className="bg-white p-4 rounded-lg shadow-sm border border-violet-100">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-violet-500 to-violet-600 flex items-center justify-center text-white font-bold text-sm">A</div>
                <div className="flex-1">
                  <h4 className="font-semibold text-sm mb-1">Adyen</h4>
                  <div className="flex gap-2 mb-2">
                    <span className="text-xs bg-emerald-50 text-emerald-700 px-2 py-1 rounded-full">98% match</span>
                    <span className="text-xs bg-blue-50 text-blue-700 px-2 py-1 rounded-full">12 roles</span>
                  </div>
                  <p className="text-xs text-[var(--color-text-secondary)]">Your Go + Kubernetes skills match 8 open positions</p>
                </div>
              </div>
            </div>
            <div className="bg-white p-4 rounded-lg shadow-sm border border-violet-100 opacity-75">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-blue-600 flex items-center justify-center text-white font-bold text-sm">M</div>
                <div className="flex-1">
                  <h4 className="font-semibold text-sm mb-1">Mollie</h4>
                  <div className="flex gap-2">
                    <span className="text-xs bg-emerald-50 text-emerald-700 px-2 py-1 rounded-full">95% match</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      ),
    },
    {
      icon: Kanban,
      title: 'Track Pipeline',
      description: 'Kanban board to manage applications and follow-ups',
      preview: (
        <div className="bg-gradient-to-br from-emerald-50 to-white p-6 rounded-xl border-2 border-emerald-100">
          <div className="grid grid-cols-3 gap-2">
            <div className="bg-white p-3 rounded-lg border border-emerald-100">
              <p className="text-xs font-semibold text-[var(--color-text-secondary)] mb-2">Applied (3)</p>
              <div className="space-y-2">
                <div className="bg-emerald-50 p-2 rounded text-xs">Adyen</div>
                <div className="bg-emerald-50 p-2 rounded text-xs">Mollie</div>
              </div>
            </div>
            <div className="bg-white p-3 rounded-lg border border-emerald-100">
              <p className="text-xs font-semibold text-[var(--color-text-secondary)] mb-2">Interview (2)</p>
              <div className="space-y-2">
                <div className="bg-blue-50 p-2 rounded text-xs">Bunq</div>
              </div>
            </div>
            <div className="bg-white p-3 rounded-lg border border-emerald-100">
              <p className="text-xs font-semibold text-[var(--color-text-secondary)] mb-2">Offer (1)</p>
              <div className="space-y-2">
                <div className="bg-violet-50 p-2 rounded text-xs">N26</div>
              </div>
            </div>
          </div>
        </div>
      ),
    },
  ];

  return (
    <section className="py-24 bg-[var(--color-card)] scroll-fade-in">
      <div className="container mx-auto px-6">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-text-primary mb-4" style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}>
            Three Tools, One Workflow
          </h2>
          <p className="text-xl text-text-secondary max-w-2xl mx-auto">
            From discovery to offer, everything you need in one place
          </p>
        </div>

        <div className="grid lg:grid-cols-3 gap-8">
          {features.map((feature) => (
            <div
              key={feature.title}
              className="group"
            >
              {/* Feature header */}
              <div className="mb-6">
                <div className="flex items-center gap-3 mb-3">
                  <div className="w-12 h-12 rounded-xl bg-accent flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                    <feature.icon className="w-6 h-6 text-white" />
                  </div>
                  <h3 className="text-2xl font-bold text-text-primary">
                    {feature.title}
                  </h3>
                </div>
                <p className="text-base text-[var(--color-text-secondary)]">
                  {feature.description}
                </p>
              </div>

              {/* Preview */}
              <div className="group-hover:scale-105 transition-transform duration-300">
                {feature.preview}
              </div>
            </div>
          ))}
        </div>

        {/* Bottom note */}
        <div className="mt-16 text-center">
          <p className="text-lg text-text-secondary">
            All features work together seamlessly—no context switching, no copy-pasting between tools
          </p>
        </div>
      </div>
    </section>
  );
}
