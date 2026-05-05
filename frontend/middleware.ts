import { NextRequest, NextResponse } from 'next/server';

const AUTH_MARKER_COOKIE = 'ta_auth';
const PROTECTED_PREFIXES = ['/app', '/admin'];

function isProtectedPath(pathname: string): boolean {
  return PROTECTED_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

export function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  if (!isProtectedPath(pathname)) {
    return NextResponse.next();
  }

  const hasFrontendAuthMarker = request.cookies.get(AUTH_MARKER_COOKIE)?.value === '1';

  if (hasFrontendAuthMarker) {
    return NextResponse.next();
  }

  const loginUrl = request.nextUrl.clone();
  loginUrl.pathname = '/auth/login';
  loginUrl.search = '';
  loginUrl.searchParams.set('returnUrl', `${pathname}${search}`);

  return NextResponse.redirect(loginUrl);
}

export const config = {
  matcher: ['/app/:path*', '/admin/:path*'],
};
