/**
 * Next.js middleware for server-side auth routing.
 *
 * P3.7: Previously protected pages used client-side auth guards in their
 * layout components. The result: protected pages would render briefly,
 * then JavaScript would notice the missing session and redirect. Users
 * saw a "flash of unauthorized content" before being kicked out.
 *
 * This middleware runs on the edge BEFORE the page renders. If the user
 * has no backend session cookie, they're redirected to /auth/login with
 * a returnUrl parameter so they land back where they were trying to go.
 *
 * Authentication state is determined by the presence of the `session_token`
 * httpOnly cookie set by the backend at /apiv1/auth/session. We can't
 * verify the JWT here (Edge runtime doesn't have JWKS access), but the
 * backend rejects requests with invalid tokens, so client-side trust of
 * "cookie present" only affects routing -- protected API calls are still
 * gated by the real auth middleware on the backend.
 */

import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

const PROTECTED_PREFIXES = ['/app', '/admin'];

const PUBLIC_AUTH_ROUTES = ['/auth/login', '/auth/signup'];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Only check protected prefixes
  const isProtected = PROTECTED_PREFIXES.some((prefix) => pathname.startsWith(prefix));
  if (!isProtected) {
    return NextResponse.next();
  }

  // Check for the backend-issued session cookie. Presence is enough at this
  // layer; backend middleware verifies the JWT signature on every API call.
  const sessionToken = request.cookies.get('session_token');
  if (sessionToken && sessionToken.value) {
    return NextResponse.next();
  }

  // No session cookie -- redirect to login with returnUrl so the user lands
  // back where they were trying to go after authenticating.
  if (PUBLIC_AUTH_ROUTES.some((route) => pathname.startsWith(route))) {
    return NextResponse.next();
  }

  const loginUrl = new URL('/auth/login', request.url);
  loginUrl.searchParams.set('returnUrl', pathname + request.nextUrl.search);
  return NextResponse.redirect(loginUrl);
}

export const config = {
  /**
   * Match protected paths only. Excludes static assets, _next, API routes,
   * favicon, and the public landing/auth pages.
   *
   * Next.js middleware runs on every request unless filtered. This matcher
   * is conservative: it only fires for /app/* and /admin/*, leaving the
   * rest of the site untouched.
   */
  matcher: ['/app/:path*', '/admin/:path*'],
};
