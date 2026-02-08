'use client';

import { MessageSquare, Search, BarChart3 } from 'lucide-react';

export default function HowItWorksSection() {
  const steps = [
    {
      icon: MessageSquare,
      title: 'Chat',
      description: 'Tell our AI where you want to go next',
      details: 'Share your skills, experience, and career goals in natural conversation. Akira extracts your profile automatically.',
      color: 'from-blue-500 to-blue-600',
      bgColor: 'bg-blue-50',
      textColor: 'text-blue-700',
    },
    {
      icon: Search,
      title: 'Explore',
      description: 'Browse ranked companies and recruiters outside the chat',
      details: 'Get personalized matches with detailed reasoning, active job counts, and recruiter contacts—all organized by relevance.',
      color: 'from-violet-500 to-violet-600',
      bgColor: 'bg-violet-50',
      textColor: 'text-violet-700',
    },
    {
      icon: BarChart3,
      title: 'Track',
      description: 'Track applications and never miss a follow-up',
      details: 'Save companies, manage your pipeline, and keep all your career search organized in one place.',
      color: 'from-emerald-500 to-emerald-600',
      bgColor: 'bg-emerald-50',
      textColor: 'text-emerald-700',
    },
  ];

  return (
    <section className="py-24 bg-[var(--color-background)] scroll-fade-in">
      <div className="container mx-auto px-6">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-text-primary mb-4" style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}>
            How It Works
          </h2>
          <p className="text-xl text-text-secondary max-w-2xl mx-auto">
            From conversation to offer in three simple steps
          </p>
        </div>

        <div className="grid md:grid-cols-3 gap-8">
          {steps.map((step, index) => (
            <div
              key={step.title}
              className="relative p-8 rounded-2xl border-2 border-[var(--color-border-light)] hover:border-accent/30 transition-all duration-300 hover:shadow-xl hover:-translate-y-0.5 group"
            >
              {/* Step number */}
              <div className="absolute -top-4 left-8 bg-[var(--color-card)] px-3 py-1 rounded-full border-2 border-[var(--color-border-light)] group-hover:border-accent/30 transition-all">
                <span className="text-sm font-bold text-accent">Step {index + 1}</span>
              </div>

              {/* Icon */}
              <div className={`w-16 h-16 rounded-2xl bg-gradient-to-br ${step.color} flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300`}>
                <step.icon className="w-8 h-8 text-white" />
              </div>

              {/* Title */}
              <h3
                className="text-2xl font-bold text-text-primary mb-3"
                style={{ fontFamily: 'var(--font-family-serif)' }}
              >
                {step.title}
              </h3>

              {/* Description */}
              <p className="text-base font-semibold text-text-secondary mb-4">
                {step.description}
              </p>

              {/* Details */}
              <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">
                {step.details}
              </p>

              {/* Decorative element */}
              <div className={`absolute -bottom-2 -right-2 w-24 h-24 ${step.bgColor} rounded-full blur-2xl opacity-0 group-hover:opacity-100 transition-opacity duration-300`}></div>
            </div>
          ))}
        </div>

        {/* Connection arrows (desktop only) */}
        <div className="hidden md:block">
          <div className="relative -mt-40 mb-24">
            <svg className="w-full h-24" viewBox="0 0 1200 100" preserveAspectRatio="none">
              <defs>
                <marker id="arrowhead" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto">
                  <polygon points="0 0, 10 3, 0 6" fill="var(--color-accent)" opacity="0.3" />
                </marker>
              </defs>
              <path
                d="M 300 50 Q 450 20, 600 50"
                stroke="var(--color-accent)"
                strokeWidth="2"
                fill="none"
                opacity="0.3"
                markerEnd="url(#arrowhead)"
              />
              <path
                d="M 700 50 Q 850 20, 1000 50"
                stroke="var(--color-accent)"
                strokeWidth="2"
                fill="none"
                opacity="0.3"
                markerEnd="url(#arrowhead)"
              />
            </svg>
          </div>
        </div>
      </div>
    </section>
  );
}
