import type { MetadataRoute } from 'next';
import { getSiteBaseUrl } from '@/lib/siteUrl';

/**
 * Dynamic robots.txt for SEO crawlers.
 *
 * Why dynamic (vs. the previous public/robots.txt static file):
 *   - The sitemap URL needs to use the same base-URL helper as sitemap.ts
 *     so dev / preview / prod all serve correct origins (audit F2).
 *   - Authenticated routes under /app/* must be disallowed so they don't
 *     appear in search results via inbound links — the static file had
 *     `Allow: /` everywhere, which is the failure mode this closes.
 *
 * Note: Next.js serves this at /robots.txt; the metadata API takes
 * precedence only when public/robots.txt is absent. The old static file
 * has been removed in this commit.
 */
export default function robots(): MetadataRoute.Robots {
  const base = getSiteBaseUrl();
  return {
    rules: [
      {
        userAgent: '*',
        allow: '/',
        // Keep gated and infra routes out of search indexes. Adding a
        // route here is also a reminder for the team that it is not
        // user-discoverable via Google.
        disallow: [
          '/app/',           // signed-in app (chat, pipeline, profile, ...)
          '/admin/',         // ops dashboards
          '/auth/callback',  // OAuth/Supabase return URL
          '/auth/reset',     // password reset flow
          '/api/',           // any internal API proxies (currently none, but defensive)
        ],
      },
    ],
    sitemap: `${base}/sitemap.xml`,
    host: base,
  };
}
