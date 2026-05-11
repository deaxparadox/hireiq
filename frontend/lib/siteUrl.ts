/**
 * Canonical origin for absolute URLs in SEO metadata (sitemap.xml, robots.txt).
 *
 * Resolution order:
 *   1. NEXT_PUBLIC_SITE_URL  — set explicitly per environment (preferred in prod).
 *   2. VERCEL_URL            — automatic on Vercel deploys; protocol-less host.
 *   3. http://localhost:3000 — dev fallback only.
 *
 * In production, refusing to silently fall back to localhost is the whole
 * point of audit F2 — a sitemap with a localhost origin would point
 * search engines at a dev box. Throwing here surfaces the misconfig at
 * build/render time instead.
 */
export function getSiteBaseUrl(): string {
  const explicit = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (explicit) {
    return explicit.replace(/\/$/, '');
  }
  if (process.env.VERCEL_URL) {
    const host = process.env.VERCEL_URL.replace(/^https?:\/\//, '').replace(/\/$/, '');
    return `https://${host}`;
  }
  if (process.env.NODE_ENV === 'production') {
    throw new Error(
      'NEXT_PUBLIC_SITE_URL or VERCEL_URL must be set in production — refusing to emit SEO metadata with a localhost origin',
    );
  }
  return 'http://localhost:3000';
}
