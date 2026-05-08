import type { Metadata } from 'next';
import Link from 'next/link';
import BackToTopButton from '@/components/legal/BackToTopButton';

export const metadata: Metadata = {
  title: 'Security — Trajectry',
  description: 'How Trajectry protects your data with encryption in transit and at rest, secure authentication, infrastructure hardening, and responsible disclosure practices.',
  openGraph: {
    title: 'Security — Trajectry',
    description: 'How Trajectry protects your data with encryption, secure authentication, and infrastructure hardening.',
    siteName: 'Trajectry',
    type: 'website',
  },
  twitter: {
    card: 'summary',
    title: 'Security — Trajectry',
    description: 'How Trajectry protects your data with encryption, secure authentication, and infrastructure hardening.',
  },
};

interface Section {
  title: string;
  body: string | string[];
  bullets?: string[];
}

const sections: Section[] = [
  {
    title: 'Overview',
    body: 'Trajectry is built with security as a foundational concern, not an afterthought. We apply defense-in-depth principles across every layer of the platform to protect your data and privacy. Here is the short version:',
    bullets: [
      'Encryption everywhere: TLS 1.2+ in transit, AES-256 at rest',
      'No advertising or marketing trackers on the platform',
      'Voice recording requires your explicit consent before every session',
      'AI providers do not train on your data',
      '24-hour acknowledgment target for security reports',
      'GDPR and CCPA compliance built in from day one',
    ],
  },
  {
    title: 'Infrastructure Security',
    body: [
      'Trajectry runs on managed cloud infrastructure from established providers. Our database and authentication layer is hosted on Supabase (built on AWS), the frontend is served through Vercel, and AI processing runs on Google Cloud.',
      'We do not operate self-managed servers. By leveraging managed services, we inherit the security controls, certifications, and operational practices of industry-leading cloud providers, including network isolation, physical security, and continuous monitoring.',
    ],
  },
  {
    title: 'Data Security',
    body: [
      'All data transmitted between your browser and our servers is encrypted with TLS 1.2 or higher. Data stored in our database is encrypted at rest using AES-256 encryption provided by Supabase on AWS infrastructure.',
      'Database backups are encrypted. Credentials, API keys, and secrets are never stored in plaintext and are managed exclusively through environment variables with access restricted to production systems.',
    ],
  },
  {
    title: 'Authentication and Access Control',
    body: 'User authentication is handled by Supabase Auth with JWT-based session management. Access controls are enforced at multiple levels:',
    bullets: [
      'JWT tokens verified using JWKS with RS256 signatures',
      'Role-based access control separating user and admin privileges',
      'Subscription-level gating for premium features',
      'Global rate limiting at 200 requests per minute with additional per-route limits',
      'Automatic session expiration and token refresh',
    ],
  },
  {
    title: 'AI and Data Processing',
    body: [
      'Trajectry uses Google Gemini to process conversations, parse resumes, and generate career recommendations. We practice data minimization: only the information necessary to fulfill your specific request is sent to the AI provider.',
      'Your data is not used to train AI models. Google Gemini processes data to generate a response and does not retain it for model improvement. All AI-generated content is presented with clear disclaimers indicating that output should be reviewed before use.',
    ],
  },
  {
    title: 'Application Security',
    body: 'We follow secure development practices throughout the application lifecycle:',
    bullets: [
      'Input validation using Pydantic models on all API endpoints to prevent injection attacks',
      'Request size limits (1 MB maximum) to mitigate abuse',
      'Security headers enforced: HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options',
      'Dependencies regularly updated and monitored for known vulnerabilities',
      'Code review required for all changes before deployment',
      'No user-supplied content is rendered as raw HTML',
    ],
  },
  {
    title: 'Voice Security',
    body: [
      'Voice onboarding sessions are powered by LiveKit using encrypted WebRTC connections. Recording and transcription require your explicit consent before every session begins. You can withdraw consent at any time.',
      'Voice transcripts are stored separately from your main profile data and are automatically deleted after 90 days. Raw audio is not retained after transcription is complete.',
    ],
  },
  {
    title: 'Email and Outreach Security',
    body: 'All outreach emails are sent through Resend with the following safeguards:',
    bullets: [
      'Suppression list enforcement to respect unsubscribe requests and prevent contacting bounced addresses',
      'Rate limiting on outreach to prevent abuse and protect sender reputation',
      'Company blacklist checks before any outreach is sent',
      'No unsolicited email is sent without user initiation',
      'Full audit trail maintained in the outreach log for transparency',
    ],
  },
  {
    title: 'Incident Response',
    body: [
      'We monitor for security events using Sentry for error tracking and PostHog for anomaly detection. Our incident response process targets a 24-hour acknowledgment window for all security reports.',
      'In the event of a confirmed data breach, affected users will be notified promptly with details about the scope, impact, and remediation steps. We conduct post-incident reviews to identify root causes and implement preventive measures.',
    ],
  },
  {
    title: 'Vulnerability Disclosure',
    body: [
      'We welcome responsible security research. If you discover a vulnerability in Trajectry, please report it through the support channel listed in your account settings or contact us at the email provided in your deployment communication.',
      'We target a 24-hour acknowledgment for all security reports and will work with you to understand and address the issue. We do not pursue legal action against researchers who report vulnerabilities in good faith.',
    ],
  },
  {
    title: 'Compliance and Contact',
    body: [
      'Trajectry is designed to comply with GDPR and CCPA requirements. We offer in-app data export and deletion, consent management for optional processing, and clear documentation of our data practices. A Data Processing Agreement (DPA) is available on request for enterprise customers.',
      'For security questions, vulnerability reports, or compliance inquiries, contact the Trajectry team through the support channel listed in your account settings or deployment communication.',
    ],
  },
];

function SectionCard({ section, index }: { section: Section; index: number }) {
  const bodyParagraphs = Array.isArray(section.body) ? section.body : [section.body];
  return (
    <section className="scroll-mt-24 border-t border-border pt-8 first:border-t-0 first:pt-0">
      <h2 className="text-[24px] font-semibold leading-tight tracking-tight text-foreground">
        {index + 1}. {section.title}
      </h2>
      {bodyParagraphs.map((p, i) => (
        <p key={i} className="mt-4 text-[15px] leading-7 text-muted-foreground">{p}</p>
      ))}
      {section.bullets && (
        <ul className="mt-4 list-disc space-y-2 pl-5">
          {section.bullets.map((b, i) => (
            <li key={i} className="text-[15px] leading-7 text-muted-foreground">{b}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default function SecurityPage() {
  return (
    <main id="top" className="legal-page min-h-screen bg-card text-foreground">
      <header className="landing-header legal-print-hidden">
        <div className="landing-header-inner">
          <Link href="/" className="landing-logo">
            Trajectry
          </Link>

          <nav className="flex items-center gap-8">
            <Link href="/#how" className="landing-nav-link hidden md:inline">
              How it works
            </Link>
            <Link href="/#faq" className="landing-nav-link hidden md:inline">
              FAQ
            </Link>
            <Link href="/auth/login" className="landing-nav-login">
              Login
            </Link>
            <Link href="/auth/signup" className="landing-nav-cta">
              Sign up
            </Link>
          </nav>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 pb-16 pt-20">
        <h1 className="max-w-3xl text-[52px] font-semibold leading-[1.02] tracking-tight text-foreground md:text-[68px]">
          How Trajectry protects your data
        </h1>
        <p className="mt-6 max-w-2xl text-[17px] leading-8 text-muted-foreground">
          Security is a core part of how we build and operate Trajectry. This page describes the technical
          and organizational measures we use to protect your data across every layer of the platform.
        </p>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-24">
        <article className="max-w-3xl">
          <div className="pb-8">
            <h2 className="text-[34px] font-semibold leading-tight tracking-tight text-foreground">
              Security
            </h2>
            <p className="mt-3 text-[14px] leading-7 text-muted-foreground">
              Last updated: April 14, 2026.
            </p>
          </div>

          <div className="space-y-10">
            {sections.map((section, index) => (
              <SectionCard key={section.title} section={section} index={index} />
            ))}
          </div>
          <p className="mt-12 border-t border-border pt-8 text-[14px] leading-6 text-muted-foreground">
            Questions about security? Email{' '}
            <a href="mailto:legal@trajectry.ai" className="text-primary underline hover:text-primary/80">
              legal@trajectry.ai
            </a>
            .
          </p>
        </article>
      </section>

      <BackToTopButton />
    </main>
  );
}
