/**
 * Next.js instrumentation: register server/edge Sentry and capture request errors.
 * Required for Sentry SDK to initialize on the server.
 */
import * as Sentry from "@sentry/nextjs";

export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    await import("./sentry.server.config");
  }

  if (process.env.NEXT_RUNTIME === "edge") {
    await import("./sentry.edge.config");
  }
}

/** Capture errors from Server Components, middleware, and proxies */
export const onRequestError = Sentry.captureRequestError;
