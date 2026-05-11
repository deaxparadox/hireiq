// Audit F2: getSiteBaseUrl must refuse to silently emit a localhost
// origin in production. Both sitemap.ts and robots.ts rely on this
// being correct — otherwise prod SEO metadata points at a dev box.

import { getSiteBaseUrl } from '../siteUrl';

const ENV_KEYS = ['NEXT_PUBLIC_SITE_URL', 'VERCEL_URL', 'NODE_ENV'] as const;

function withEnv<T>(patch: Record<string, string | undefined>, fn: () => T): T {
  const saved: Record<string, string | undefined> = {};
  for (const k of ENV_KEYS) saved[k] = process.env[k];
  for (const [k, v] of Object.entries(patch)) {
    if (v === undefined) delete process.env[k];
    else process.env[k] = v;
  }
  try {
    return fn();
  } finally {
    for (const k of ENV_KEYS) {
      const v = saved[k];
      if (v === undefined) delete process.env[k];
      else process.env[k] = v;
    }
  }
}

describe('getSiteBaseUrl (audit F2)', () => {
  it('returns NEXT_PUBLIC_SITE_URL verbatim (sans trailing slash)', () => {
    const result = withEnv(
      { NEXT_PUBLIC_SITE_URL: 'https://trajectry.ai/', VERCEL_URL: undefined, NODE_ENV: 'production' },
      getSiteBaseUrl,
    );
    expect(result).toBe('https://trajectry.ai');
  });

  it('falls back to VERCEL_URL with https scheme when NEXT_PUBLIC_SITE_URL absent', () => {
    const result = withEnv(
      { NEXT_PUBLIC_SITE_URL: undefined, VERCEL_URL: 'preview-abc123.vercel.app', NODE_ENV: 'production' },
      getSiteBaseUrl,
    );
    expect(result).toBe('https://preview-abc123.vercel.app');
  });

  it('strips an existing scheme from VERCEL_URL before adding https', () => {
    // Vercel sometimes provides the bare host, sometimes a full URL.
    const result = withEnv(
      { NEXT_PUBLIC_SITE_URL: undefined, VERCEL_URL: 'http://x.vercel.app/', NODE_ENV: 'production' },
      getSiteBaseUrl,
    );
    expect(result).toBe('https://x.vercel.app');
  });

  it('throws in production if neither env var is set — must NOT silently localhost', () => {
    expect(() =>
      withEnv(
        { NEXT_PUBLIC_SITE_URL: undefined, VERCEL_URL: undefined, NODE_ENV: 'production' },
        getSiteBaseUrl,
      ),
    ).toThrow(/NEXT_PUBLIC_SITE_URL|VERCEL_URL/);
  });

  it('returns localhost in development as a deliberate fallback', () => {
    const result = withEnv(
      { NEXT_PUBLIC_SITE_URL: undefined, VERCEL_URL: undefined, NODE_ENV: 'development' },
      getSiteBaseUrl,
    );
    expect(result).toBe('http://localhost:3000');
  });

  it('treats whitespace-only NEXT_PUBLIC_SITE_URL as unset', () => {
    // Avoids the footgun where someone sets the var to "" in Vercel and
    // we silently emit a sitemap with an empty origin.
    expect(() =>
      withEnv(
        { NEXT_PUBLIC_SITE_URL: '   ', VERCEL_URL: undefined, NODE_ENV: 'production' },
        getSiteBaseUrl,
      ),
    ).toThrow();
  });
});
