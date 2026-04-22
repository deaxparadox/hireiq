import Link from 'next/link';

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

function SectionCard({ section }: { section: Section }) {
  const bodyParagraphs = Array.isArray(section.body) ? section.body : [section.body];
  return (
    <section className="rounded-2xl border border-border bg-muted p-6">
      <h2 className="text-lg font-semibold">{section.title}</h2>
      {bodyParagraphs.map((p, i) => (
        <p key={i} className="mt-3 text-sm leading-7 text-muted-foreground">{p}</p>
      ))}
      {section.bullets && (
        <ul className="mt-3 list-disc pl-5 space-y-1.5">
          {section.bullets.map((b, i) => (
            <li key={i} className="text-sm leading-7 text-muted-foreground">{b}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default function PrivacyPage() {
  return (
    <main className="min-h-screen bg-card px-6 py-12 text-foreground">
      <div className="mx-auto max-w-4xl space-y-10">
        <div className="space-y-4">
          <Link href="/" className="text-sm font-medium text-primary hover:underline underline-offset-4">
            Back to Trajectry
          </Link>
          <div className="space-y-3">
            <p className="text-sm uppercase tracking-[0.18em] text-muted-foreground">Privacy Policy</p>
            <h1 className="text-4xl font-semibold tracking-tight">How Trajectry handles your data</h1>
            <p className="max-w-3xl text-base leading-7 text-muted-foreground">
              This policy explains how Trajectry collects, uses, stores, and protects your personal data when you
              create an account, chat with Akira, upload a resume, save companies or jobs, send outreach,
              use voice onboarding, or interact with any other feature of the platform.
            </p>
            <p className="text-sm text-muted-foreground">Effective date: April 10, 2026</p>
          </div>
        </div>

        <div className="grid gap-5">
          {sections.map((section) => (
            <SectionCard key={section.title} section={section} />
          ))}
        </div>
      </div>
    </main>
  );
}
