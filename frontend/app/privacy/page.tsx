import type { Metadata } from 'next';
import Link from 'next/link';
import BackToTopButton from '@/components/legal/BackToTopButton';

export const metadata: Metadata = {
  title: 'Privacy Policy — Trajectry',
  description: 'How Trajectry collects, uses, and protects your personal data, including account information, usage data, and your rights under applicable privacy laws.',
  openGraph: {
    title: 'Privacy Policy — Trajectry',
    description: 'How Trajectry collects, uses, and protects your personal data.',
    siteName: 'Trajectry',
    type: 'website',
  },
  twitter: {
    card: 'summary',
    title: 'Privacy Policy — Trajectry',
    description: 'How Trajectry collects, uses, and protects your personal data.',
  },
};

interface Section {
  title: string;
  body: string | string[];
  bullets?: string[];
}

const sections: Section[] = [
  {
    title: 'What We Collect',
    body: 'We collect the following categories of data to deliver and improve the Trajectry service:',
    bullets: [
      'Account data: email address, password hash, and authentication tokens',
      'Profile data: target role, industry, skills, preferences, location, experience, and career goals',
      'Conversation data: chat messages with Akira, session context, and interaction history',
      'Resume data: uploaded files, parsed content including work experience, education, and skills',
      'Voice data: LiveKit session transcripts collected only with your explicit consent',
      'Analytics data: PostHog usage events collected only after you opt in',
      'Technical data: Sentry error reports, IP addresses for rate limiting, and browser metadata for debugging',
    ],
  },
  {
    title: 'How We Use Data',
    body: 'Your data is used for the following purposes:',
    bullets: [
      'Personalizing company and job recommendations based on your profile and preferences',
      'Generating AI-powered career advice, outreach drafts, and portfolio content',
      'Parsing and analyzing your resume to build and enrich your profile',
      'Conducting voice onboarding sessions to capture your preferences hands-free',
      'Delivering email communications you initiate through the outreach features',
      'Maintaining platform security, preventing abuse, and enforcing rate limits',
      'Providing customer support and responding to your inquiries',
      'Improving the service through aggregated, de-identified analytics (opt-in only)',
    ],
  },
  {
    title: 'Legal Basis for Processing',
    body: [
      'Under GDPR Article 6, we process your data on the following legal bases: contract performance (delivering the service you signed up for), legitimate interest (security, fraud prevention, and service improvement), and consent (analytics tracking via PostHog and voice recording via LiveKit).',
      'You may withdraw consent for optional processing at any time through the app settings without affecting the lawfulness of processing performed prior to withdrawal.',
    ],
  },
  {
    title: 'Service Providers',
    body: 'We share data with the following third-party providers only as necessary to deliver specific features:',
    bullets: [
      'Supabase: database hosting and authentication infrastructure',
      'Google Gemini: AI processing of conversations, resume content, and profile data to generate recommendations and advice',
      'LiveKit: voice session hosting and real-time communication (with your consent)',
      'Resend: email delivery for outreach messages you initiate',
      'PostHog: product analytics (opt-in only, no data sent until you consent)',
      'Sentry: error monitoring and crash reporting for service reliability',
      'Apollo and Prospeo: contact lookup for networking features (no user PII is sent to these providers)',
      'PredictLeads: company intelligence and job data enrichment (no user PII is sent)',
      'Stripe: payment processing for subscription billing',
    ],
  },
  {
    title: 'Cookies and Tracking',
    body: [
      'Trajectry does not use advertising or marketing cookies. We use only essential cookies required for authentication and session management.',
      'PostHog analytics tracking is disabled by default and activates only after you explicitly opt in through your account settings. Sentry collects error data for service reliability but does not track individual user behavior.',
    ],
  },
  {
    title: 'Data Security',
    body: [
      'All data in transit is protected with TLS 1.2 or higher encryption. Data at rest is encrypted using AES-256 encryption provided by Supabase (hosted on AWS infrastructure).',
      'Access to production systems is restricted through role-based access controls. Credentials and API keys are never stored in plaintext and are managed exclusively through environment variables.',
    ],
  },
  {
    title: 'Data Retention',
    body: 'We retain your data for the following periods:',
    bullets: [
      'Account and profile data: retained while your account is active, plus 30 days after a deletion request to allow for recovery',
      'Conversation logs: retained for 12 months, then automatically purged',
      'Voice transcripts: retained for 90 days after the session, then deleted',
      'Analytics data (PostHog): retained for 12 months if you opted in',
      'Error reports (Sentry): retained for 90 days',
      'Billing records: retained as required by applicable financial regulations',
    ],
  },
  {
    title: 'Your Rights and Choices',
    body: [
      'Under GDPR and similar privacy regulations, you have the right to access, rectify, erase, restrict processing of, port, and object to the processing of your personal data.',
      'You can exercise these rights directly in the app: export your data from settings, delete your account and all associated data, opt out of analytics tracking, and withdraw voice recording consent at any time. For requests that cannot be handled in-app, contact us through the support channel listed in your account.',
    ],
  },
  {
    title: 'International Data Transfers',
    body: 'Your data may be processed in the United States and the European Union through our infrastructure providers (Supabase on AWS, Vercel, and Google Cloud). Where data is transferred outside the EEA, we rely on standard contractual clauses or other appropriate safeguards to ensure adequate protection of your personal data.',
  },
  {
    title: 'Children\u2019s Privacy',
    body: 'Trajectry is not directed at individuals under the age of 16. We do not knowingly collect personal data from children. If we become aware that we have collected data from a child under 16, we will take steps to delete that data promptly.',
  },
  {
    title: 'CCPA Notice',
    body: [
      'If you are a California resident, you have the right to know what personal information we collect, request deletion of your data, and opt out of the sale of personal information. Trajectry does not sell your personal data to third parties.',
      'We will not discriminate against you for exercising any of your CCPA rights. To submit a request, use the in-app settings or contact us through the support channel.',
    ],
  },
  {
    title: 'Changes to This Policy',
    body: 'We may update this Privacy Policy from time to time. Material changes will be communicated through in-product notifications and, where feasible, via email. We encourage you to review this page periodically. Your continued use of Trajectry after changes are posted constitutes acceptance of the updated policy.',
  },
  {
    title: 'Contact',
    body: 'For privacy questions, data access requests, or deletion requests that cannot be handled through the in-app settings, contact the Trajectry team through the support channel listed in your account settings or deployment communication.',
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

export default function PrivacyPage() {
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
            <Link
              href="/auth/signup"
              className="landing-nav-cta"
            >
              Sign up
            </Link>
          </nav>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 pb-16 pt-20">
        <h1 className="max-w-3xl text-[52px] font-semibold leading-[1.02] tracking-tight text-foreground md:text-[68px]">
          Privacy Policy
        </h1>
        <p className="mt-6 max-w-2xl text-[17px] leading-8 text-muted-foreground">
          What data we collect about you, how we use it, who we share it with,
          and the rights you have to access, correct, or delete it.
        </p>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-24">
        <article className="max-w-3xl">
          <div className="pb-8">
            <h2 className="text-[34px] font-semibold leading-tight tracking-tight text-foreground">
              Privacy Policy
            </h2>
            <p className="mt-3 text-[14px] leading-7 text-muted-foreground">
              Effective from April 10, 2026. Read this alongside our{' '}
              <Link href="/terms" className="underline hover:text-foreground">
                Terms of Service
              </Link>
              .
            </p>
          </div>

          <div className="space-y-10">
            {sections.map((section, index) => (
              <SectionCard key={section.title} section={section} index={index} />
            ))}
          </div>
          <p className="mt-12 border-t border-border pt-8 text-[14px] leading-6 text-muted-foreground">
            Questions about this policy? Email{' '}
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
