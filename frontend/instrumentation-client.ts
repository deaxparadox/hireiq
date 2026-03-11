/**
 * Sentry client-side (browser) configuration.
 * Replaces sentry.client.config.ts for Turbopack compatibility.
 */
import * as Sentry from "@sentry/nextjs";

const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;
const environment =
  process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT ||
  process.env.SENTRY_ENVIRONMENT ||
  "development";

if (dsn) {
  Sentry.init({
    dsn,
    environment,
    tracesSampleRate: 0.1,
    replaysSessionSampleRate: 0,
    replaysOnErrorSampleRate: 0.1,
    sendDefaultPii: false,
  });
}

/** Instrument client-side navigations for tracing */
export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
