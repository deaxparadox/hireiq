# LiveKit Voice Agent Integration

## Overview

The LiveKit voice agent powers the **Personalize** flow: users sign in, open the profile view, and have a conversation with Akira. Profile and assessment data are saved to Supabase (`user_profiles`, `user_assessments`). The backend sets the participant identity from the authenticated user so the agent can associate data with the correct account.

## Architecture

```
┌─────────────┐    POST /livekit/token (auth required)    ┌──────────────┐
│   Frontend  │ ─────────────────────────────────────────▶│  Backend API │
│  (Next.js)  │    Bearer JWT; identity = current_user.id │  (FastAPI)   │
└─────────────┘◀───────────────────────────────────────── └──────────────┘
       │              { token, identity, room }                    │
       │                                                             │
       │  connect(LIVEKIT_URL, token)                               │
       ▼                                                             │
┌─────────────┐         WebSocket / room                 ┌──────────────┐
│ LiveKit SDK │ ◀───────────────────────────────────────▶│ LiveKit      │
│  (client)   │         participant identity (UUID)      │  Server      │
└─────────────┘                                           └──────────────┘
                                                                  │
                                                                  │ agent dispatch
                                                                  ▼
                                                          ┌──────────────┐
                                                          │ Voice Agent  │
                                                          │ (Python)     │
                                                          │ user_id from │
                                                          │ participant  │
                                                          └──────────────┘
                                                                  │
                                                                  ▼
                                                          Supabase (user_profiles,
                                                                   user_assessments)
```

## Auth and identity

- **Token endpoint:** `POST /livekit/token` **requires authentication**. The backend ignores any identity in the request body and sets `identity = current_user.id` (Supabase user UUID).
- **Frontend:** Sends `Authorization: Bearer <session.access_token>` and gets a token; connects to the room with that token. No client-supplied identity is used.
- **Voice agent:** Reads `participant.identity` after `ctx.connect()`, validates it is a UUID (Supabase user id format), and uses it as `user_id` for profile/assessment writes. Non-UUID identities are treated as unauthenticated (no save).

## Frontend flow

1. **Personalize (landing)** → `/app?view=profile`. If not signed in, redirect to `/auth/login?returnUrl=/app?view=profile`.
2. **Sidebar** opens **ProfileModal** when `view=profile` or when the user clicks **Profile**.
3. **ProfileModal** shows **AkiraOnboarding** (voice) for the onboarding conversation. When the voice bot saves the profile, the modal polls `GET /user/profile` and shows “Profile Complete” then redirects.
4. **Viewing/editing profile:** The same **ProfileModal** is used. From the sidebar, **Profile** opens the modal with the full form (tabs: Essential, Career Priorities, Resume, etc.). So users can always open Profile to see or edit their data after the voice flow; the form is not removed.

**Active components:**

- `AkiraOnboarding` – voice UI used inside ProfileModal for Personalize.
- `ProfileModal` – contains AkiraOnboarding and the profile form (tabs); used for both “Personalize” and “Profile” in the sidebar.
- `useLiveKit` – requires session; passes `session.access_token` to `getLiveKitToken`.

**Deprecated / unused:**

- `VoiceCall.tsx` – not rendered anywhere; replaced by AkiraOnboarding. Kept for reference only.

## Backend

- **Token:** `backend/routes/livekit_routes.py` – `require_auth`, identity from `current_user.id`.
- **Agent:** `backend/agents/voice_agent.py` – `ctx.connect()` then read first remote participant identity; validate UUID; pass `user_id` to `Assistant`; save to `user_profiles` (by `user_id` / row `id`) and `user_assessments` only (no `interview_analytics`).
- **DB:** `backend/agents/database.py` – Supabase client with **service role key** (bypasses RLS). The agent must only use `user_id` from the validated participant identity set by our token.

## Data stored

- **user_profiles:** Insert or update by `user_id`; update uses row `id` to avoid email mismatch.
- **user_assessments:** One row per assessment; columns include `user_id`, `resume_email`, and the 8 score fields. No writes to `interview_analytics`.

## Environment

**Frontend (.env.local):**

- `NEXT_PUBLIC_LIVEKIT_URL` – LiveKit WebSocket URL
- `NEXT_PUBLIC_API_URL` – Backend base URL

**Backend (.env):**

- `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (for voice agent DB writes)
- `OPENAI_API_KEY` (for agent LLM)

## Security notes

- Identity is set by the backend from auth; the client cannot spoof another user’s id.
- The agent validates that `participant.identity` is a UUID before using it as `user_id`.
- Service role bypasses RLS; the agent must only use the validated `user_id` from the token flow (no client-controlled user id).
