import Link from 'next/link';

const sections = [
  {
    title: 'What We Collect',
    body: 'We collect account details, profile data you provide, conversation content, saved companies and jobs, outreach activity, resume uploads, and optional voice session transcripts needed to deliver the product.',
  },
  {
    title: 'How We Use Data',
    body: 'We use your data to personalize job and company recommendations, support profile building, generate outreach and portfolio material, run voice onboarding, maintain security, and provide customer support.',
  },
  {
    title: 'Service Providers',
    body: 'Depending on the feature you use, data may be processed by Supabase, Google Gemini, LiveKit, Resend, PostHog, Sentry, Apollo, Prospeo, and PredictLeads. We only enable optional analytics after you opt in.',
  },
  {
    title: 'Retention And Deletion',
    body: 'We keep your account data while your account is active or until you ask us to delete it, subject to limited legal, security, or fraud-prevention retention requirements. In-product export and deletion flows are available from settings.',
  },
  {
    title: 'Your Choices',
    body: 'You can review or edit your profile, export your data, request deletion, and control optional analytics in the app settings. Voice onboarding requires explicit consent before the call starts.',
  },
  {
    title: 'Contact',
    body: 'For privacy questions or deletion requests outside the app, contact the team operating Trajectry through the support channel listed in your deployment or customer communication.',
  },
];

export default function PrivacyPage() {
  return (
    <main className="min-h-screen bg-white px-6 py-12 text-slate-900">
      <div className="mx-auto max-w-4xl space-y-10">
        <div className="space-y-4">
          <Link href="/" className="text-sm font-medium text-[var(--color-accent)] hover:underline underline-offset-4">
            Back to Trajectry
          </Link>
          <div className="space-y-3">
            <p className="text-sm uppercase tracking-[0.18em] text-slate-500">Privacy Policy</p>
            <h1 className="text-4xl font-semibold tracking-tight">How Trajectry handles your data</h1>
            <p className="max-w-3xl text-base leading-7 text-slate-600">
              This policy explains how Trajectry processes personal data when you create an account, chat with Akira,
              upload a resume, save companies or jobs, send outreach, or use voice onboarding.
            </p>
            <p className="text-sm text-slate-500">Effective date: April 10, 2026</p>
          </div>
        </div>

        <div className="grid gap-5">
          {sections.map((section) => (
            <section key={section.title} className="rounded-2xl border border-slate-200 bg-slate-50 p-6">
              <h2 className="text-lg font-semibold">{section.title}</h2>
              <p className="mt-3 text-sm leading-7 text-slate-600">{section.body}</p>
            </section>
          ))}
        </div>

        <section className="rounded-2xl border border-slate-200 p-6">
          <h2 className="text-lg font-semibold">GDPR Notes</h2>
          <p className="mt-3 text-sm leading-7 text-slate-600">
            If you are in the EEA, UK, or another jurisdiction with similar privacy rights, you may have rights to
            access, correct, export, restrict, object to, or delete your personal data. We use the data you provide to
            perform the service you request and to keep the platform secure.
          </p>
          <p className="mt-3 text-sm leading-7 text-slate-600">
            Optional analytics are off until you consent. Operational logs and security records may still be processed
            when necessary to protect the service and investigate abuse.
          </p>
        </section>
      </div>
    </main>
  );
}
