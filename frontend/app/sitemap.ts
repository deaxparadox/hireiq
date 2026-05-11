import type { MetadataRoute } from 'next';

/**
 * Canonical origin for absolute URLs in sitemap.xml.
 * Prefer NEXT_PUBLIC_SITE_URL in production (e.g. https://trajectry.ai).
 */
function getBaseUrl(): string {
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
      'NEXT_PUBLIC_SITE_URL or VERCEL_URL must be set in production — refusing to emit a sitemap with a localhost origin',
    );
  }
  return 'http://localhost:3000';
}

/**
 * Public, indexable routes (marketing + legal + auth entry).
 * Keep in sync with public routes under app/ — omit /app/* , /admin/* ,
 * auth callback, and other gated/internal routes.
 */
const PUBLIC_PATHS: Array<{
  path: string;
  changeFrequency: MetadataRoute.Sitemap[number]['changeFrequency'];
  priority: number;
}> = [
  { path: '/', changeFrequency: 'weekly', priority: 1 },
  { path: '/about', changeFrequency: 'monthly', priority: 0.8 },
  { path: '/privacy', changeFrequency: 'monthly', priority: 0.4 },
  { path: '/terms', changeFrequency: 'monthly', priority: 0.4 },
  { path: '/security', changeFrequency: 'monthly', priority: 0.4 },
  { path: '/auth/login', changeFrequency: 'monthly', priority: 0.5 },
  { path: '/auth/signup', changeFrequency: 'monthly', priority: 0.6 },
];

export default function sitemap(): MetadataRoute.Sitemap {
  const base = getBaseUrl();
  const now = new Date();

  return PUBLIC_PATHS.map(({ path, changeFrequency, priority }) => ({
    url: `${base}${path === '/' ? '' : path}`,
    lastModified: now,
    changeFrequency,
    priority,
  }));
}
