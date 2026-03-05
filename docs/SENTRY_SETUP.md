# Sentry Error Tracking Setup

This project integrates [Sentry](https://sentry.io) for backend (FastAPI) and frontend (Next.js) error tracking.

## Environment variables

- **Backend** (root `.env` or `backend/.env`): `SENTRY_DSN_BACKEND`, `SENTRY_ENVIRONMENT`
- **Frontend** (`frontend/.env.local` or root `.env`): `NEXT_PUBLIC_SENTRY_DSN`, `SENTRY_DSN` (optional, falls back to `NEXT_PUBLIC_SENTRY_DSN`), `SENTRY_ENVIRONMENT`. For source map upload: `SENTRY_AUTH_TOKEN`, optional `SENTRY_ORG`, `SENTRY_PROJECT`

## Alert rules (Sentry UI)

Configure these in **Sentry → Alerts → Create Alert**:

1. **Error rate spike**  
   - Type: Metric (or Issues)  
   - Condition: e.g. “The number of errors is above 50 in 1 hour” (adjust threshold to your traffic)  
   - Action: Email / Slack / PagerDuty

2. **New error types**  
   - Type: Issue Alert  
   - Condition: “A new issue is created” or “First seen”  
   - Action: Notify on new issue types

## Source maps

- Backend: Python stack traces are readable without extra config.
- Frontend: Set `SENTRY_AUTH_TOKEN` (and optionally `SENTRY_ORG`, `SENTRY_PROJECT`) so `next build` uploads source maps. Create the token at [Sentry → Settings → Auth Tokens](https://sentry.io/settings/account/api/auth-tokens/) with `project:releases` and `org:read`.

## Verification

- **Backend**: Trigger an error (e.g. invalid request to a protected endpoint); it should appear in the Sentry backend project with tags `error_id`, `node_name`, `thread_id` and context `career_advisor`.
- **Frontend**: Trigger a client or server error; it should appear in the Sentry frontend project. With source maps uploaded, stack traces show original file:line.
