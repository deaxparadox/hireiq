'use client';

import { Quote } from 'lucide-react';

export default function SocialProofSection() {
  const testimonials = [
    {
      quote: "I went from 50 generic applications to 12 targeted conversations. Got 3 offers in 6 weeks.",
      author: "Sarah K.",
      role: "Product Manager",
      location: "Amsterdam",
      avatar: "SK",
      color: "from-blue-500 to-blue-600",
    },
    {
      quote: "Finally, a tool that understands career switchers. The recruiter connections alone were worth it.",
      author: "James L.",
      role: "Software Engineer",
      location: "London",
      avatar: "JL",
      color: "from-violet-500 to-violet-600",
    },
    {
      quote: "Wish I had this 2 years ago. Would've saved months of spray-and-pray applying.",
      author: "Maria G.",
      role: "UX Designer",
      location: "Berlin",
      avatar: "MG",
      color: "from-emerald-500 to-emerald-600",
    },
  ];

  return (
    <section className="py-24 bg-[var(--color-background)] scroll-fade-in">
      <div className="container mx-auto px-6">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-bold text-text-primary mb-4" style={{ fontFamily: 'var(--font-serif), Georgia, serif' }}>
            Loved by Career Explorers
          </h2>
          <p className="text-xl text-text-secondary max-w-2xl mx-auto">
            Join hundreds of professionals finding their next role with precision
          </p>
        </div>

        {/* Testimonials Grid */}
        <div className="grid md:grid-cols-3 gap-8 mb-16">
          {testimonials.map((testimonial) => (
            <div
              key={testimonial.author}
              className="bg-[var(--color-card)] p-8 rounded-2xl border-2 border-[var(--color-border-light)] hover:border-accent/30 transition-all duration-300 hover:shadow-xl hover:-translate-y-0.5 relative group"
            >
              {/* Quote icon */}
              <div className="absolute -top-4 left-6 w-10 h-10 bg-[var(--color-accent-light)] rounded-full flex items-center justify-center">
                <Quote className="w-5 h-5 text-accent" />
              </div>

              {/* Quote */}
              <blockquote className="text-lg text-[var(--color-text-secondary)] leading-relaxed mb-6 mt-2">
                "{testimonial.quote}"
              </blockquote>

              {/* Author */}
              <div className="flex items-center gap-4">
                <div className={`w-12 h-12 rounded-full bg-gradient-to-br ${testimonial.color} flex items-center justify-center text-white font-bold text-sm`}>
                  {testimonial.avatar}
                </div>
                <div>
                  <p className="font-semibold text-text-primary">{testimonial.author}</p>
                  <p className="text-sm text-[var(--color-text-secondary)]">{testimonial.role}</p>
                  <p className="text-xs text-[var(--color-text-muted)]">{testimonial.location}</p>
                </div>
              </div>
            </div>
          ))}
        </div>

      </div>
    </section>
  );
}
