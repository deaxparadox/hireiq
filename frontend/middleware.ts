import { createServerClient, type CookieOptions } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';

const PROTECTED_PREFIXES = ['/app', '/admin', '/employer'];

// Paths under PROTECTED_PREFIXES that are publicly accessible without auth.
// /app/chat is open so the landing-page "Explore Matches" button works for all users.
// /employer/auth is open so employers can reach login/signup without a session.
const PUBLIC_APP_PATHS = ['/app/chat', '/employer/auth'];

function isProtectedPath(pathname: string): boolean {
  if (PUBLIC_APP_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`))) {
    return false;
  }
  return PROTECTED_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

/**
 * Build a per-request CSP that uses a nonce instead of `unsafe-inline`
 * for script-src. Next.js automatically reads the `x-nonce` request
 * header and applies it to its own inline scripts (__NEXT_DATA__, RSC
 * hydration), so removing `unsafe-inline` here is safe as long as the
 * header is set on the incoming request.
 *
 * style-src keeps `unsafe-inline` because Tailwind v4 + Next CSS chunks
 * generate inline <style> tags during dev and hydration that aren't
 * nonce-aware. Tightening style-src is a separate refactor (would need
 * Next's `experimental.serverActions` config or moving to nonce-aware
 * styled-components — out of scope for this change).
 *
 * dev keeps `unsafe-eval` for React Refresh / HMR. Prod bundles emit
 * no eval(), so prod CSP is the strict one.
 */
function buildCspWithNonce(nonce: string, isProd: boolean): string {
  return [
    "default-src 'self'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
    "object-src 'none'",
    "img-src 'self' data: blob: https:",
    "font-src 'self' data:",
    "style-src 'self' 'unsafe-inline'",
    isProd
      ? `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'`
      : `script-src 'self' 'nonce-${nonce}' 'unsafe-inline' 'unsafe-eval' https://eu-assets.i.posthog.com`,
    isProd
      ? "connect-src 'self' https: wss:"
      : "connect-src 'self' http: https: ws: wss:",
    "worker-src 'self' blob:",
    "media-src 'self' blob:",
    "form-action 'self'",
  ].join('; ');
}

/**
 * Generate a base64-encoded random nonce. crypto.randomUUID() is
 * cryptographically random and works in both Node and Edge runtimes.
 */
function generateNonce(): string {
  // 16 raw bytes → 22 base64 chars after stripping padding. Plenty for
  // CSP nonce purposes (CSP3 requires at least 16 random bytes worth).
  const uuid = crypto.randomUUID().replace(/-/g, '');
  return Buffer.from(uuid, 'hex').toString('base64');
}

export async function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  // Generate a nonce regardless of whether this is a protected path —
  // every HTML response under the matcher gets a per-request CSP.
  const nonce = generateNonce();
  const isProd = process.env.NODE_ENV === 'production';
  const csp = buildCspWithNonce(nonce, isProd);

  // Forward the nonce to Next's render layer via the request header.
  // Server components can read it via `headers().get('x-nonce')` and
  // stamp it on <Script> tags. Next.js's built-in inline scripts pick
  // this up automatically.
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set('x-nonce', nonce);

  if (!isProtectedPath(pathname)) {
    const response = NextResponse.next({ request: { headers: requestHeaders } });
    response.headers.set('Content-Security-Policy', csp);
    return response;
  }

  const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!supabaseUrl || !supabaseAnonKey) {
    // Misconfiguration: avoid leaving /app open with no way to validate sessions
    return NextResponse.json(
      { error: 'Server authentication is not configured.' },
      { status: 503 }
    );
  }

  let supabaseResponse = NextResponse.next({ request: { headers: requestHeaders } });

  const supabase = createServerClient(supabaseUrl, supabaseAnonKey, {
    cookies: {
      getAll() {
        return request.cookies.getAll();
      },
      setAll(cookiesToSet: { name: string; value: string; options: CookieOptions }[]) {
        cookiesToSet.forEach(({ name, value }) => {
          request.cookies.set(name, value);
        });
        supabaseResponse = NextResponse.next({ request: { headers: requestHeaders } });
        cookiesToSet.forEach(({ name, value, options }) => {
          supabaseResponse.cookies.set(name, value, options);
        });
      },
    },
  });

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (user) {
    supabaseResponse.headers.set('Content-Security-Policy', csp);
    return supabaseResponse;
  }

  const loginUrl = request.nextUrl.clone();
  loginUrl.pathname = pathname.startsWith('/employer') ? '/employer/auth/login' : '/auth/login';
  loginUrl.search = '';
  loginUrl.searchParams.set('returnUrl', `${pathname}${search}`);
  const redirect = NextResponse.redirect(loginUrl);
  redirect.headers.set('Content-Security-Policy', csp);
  return redirect;
}

// Match every page so the per-request CSP + nonce flow runs on the
// initial HTML response. Static assets under /_next/static are excluded
// (they don't need a CSP nonce). The matcher syntax is Next.js's
// "negative lookahead" pattern for static asset paths.
export const config = {
  matcher: [
    // Run on every path EXCEPT static assets and Next internals.
    '/((?!api|_next/static|_next/image|favicon.ico|robots.txt|sitemap.xml).*)',
  ],
};
