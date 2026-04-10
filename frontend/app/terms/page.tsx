import Link from 'next/link';

const sections = [
  {
    title: 'Using The Service',
    body: 'You may use Trajectry to manage your job search, profile, saved opportunities, outreach drafts, and AI-assisted conversations. You are responsible for the accuracy of the information you submit and for how you use generated content.',
  },
  {
    title: 'Accounts And Security',
    body: 'Keep your sign-in credentials secure and do not share your account. You are responsible for activity that occurs through your account unless you report unauthorized access promptly.',
  },
  {
    title: 'AI And Third-Party Services',
    body: 'Some features rely on third-party infrastructure and AI systems. Results may be incomplete or inaccurate and should be reviewed before you rely on them for applications, outreach, or career decisions.',
  },
  {
    title: 'Acceptable Use',
    body: 'Do not use the platform to violate laws, scrape or abuse third-party systems, send unlawful outreach, impersonate others, interfere with service availability, or upload malicious content.',
  },
  {
    title: 'Suspension And Termination',
    body: 'We may suspend or terminate access for fraud, abuse, security issues, legal risk, or material violations of these terms.',
  },
  {
    title: 'Liability',
    body: 'Trajectry is provided on an as-is basis. To the extent permitted by law, we disclaim warranties and are not liable for indirect, incidental, or consequential damages arising from your use of the service.',
  },
];

export default function TermsPage() {
  return (
    <main className="min-h-screen bg-white px-6 py-12 text-slate-900">
      <div className="mx-auto max-w-4xl space-y-10">
        <div className="space-y-4">
          <Link href="/" className="text-sm font-medium text-[var(--color-accent)] hover:underline underline-offset-4">
            Back to Trajectry
          </Link>
          <div className="space-y-3">
            <p className="text-sm uppercase tracking-[0.18em] text-slate-500">Terms of Service</p>
            <h1 className="text-4xl font-semibold tracking-tight">Terms for using Trajectry</h1>
            <p className="max-w-3xl text-base leading-7 text-slate-600">
              These terms govern access to Trajectry, including Akira chat, saved companies, resume tooling, voice
              onboarding, and outreach support features.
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
          <h2 className="text-lg font-semibold">Contact And Updates</h2>
          <p className="mt-3 text-sm leading-7 text-slate-600">
            We may update these terms as the product changes. Material updates should be communicated in-product or
            through the contact details associated with your account. Continued use after an update means you accept the
            revised terms where permitted by law.
          </p>
        </section>
      </div>
    </main>
  );
}
