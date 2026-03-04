# Agency Brief — Frontend Design Polish

## Email Draft (copy-paste ready)

---

**Subject:** Frontend Design Polish — Working Next.js App, Need Visual Refinement

Hi team,

We're building **Interestink** — an AI-powered career discovery platform that matches professionals to companies based on skills, goals, and career trajectory.

**Current state:**
We have a fully functional Next.js 15 frontend (React 19, TypeScript, Tailwind CSS v4) connected to a FastAPI backend, Supabase auth, and a LiveKit voice agent. All features work — AI chat, company matching, application tracking, saved pipeline, voice onboarding, admin dashboard. The product is functional but the UI needs professional visual refinement.

**What we're looking for:**
A team to **polish our existing codebase** — not a rebuild. We want better visual design, spacing, typography, micro-interactions, and overall feel across all screens. Desktop-first (mobile responsiveness is a separate phase later).

**The app has two modes:**

*When not logged in:*
- Landing page (hero section, How It Works, Why We're Different, Three Tools workflow preview, testimonials, CTA section, footer)
- Login / Signup (split-panel layout — dark left, form right)
- Explore chat works without auth (welcome state + suggestion chips)
- Matches, Saved Companies, Tracking — show sign-up CTAs for unauthenticated users

*When logged in:*
- Voice onboarding with Akira (full-screen AI voice conversation for new users)
- Explore chat with company results side panel (tier badges, match %, skill tags, "Why you match")
- Matches view (company card grid ranked by fit)
- Saved Companies (3-panel layout: Prospects + Connect contacts + Engage email composer with AI tone selector)
- Tracking (3 tabs: Overview stats + pipeline, Activities timeline, Reminders)
- Profile modal (5 tabs: Goal, Priorities, Resume upload, Power Skills, Your Persona with AI portfolio generation)
- Settings (Notifications, Appearance with theme picker, Privacy with data export)
- Help Center, Tasks, Language selector, Upgrade Plan (Free/Pro/Max pricing)
- Admin: Dashboard, User Management, Audit Logs
- Profile dropdown with full menu including admin section

**Tech stack:**
Next.js 15.3.4 (App Router) · React 19 · TypeScript 5 · Tailwind CSS v4 with custom design tokens · Supabase · LiveKit · Framer Motion · Lucide icons

**Design system already in place:**
Purple accent (#6C5CE7), warm off-white background (#FAFAF7), sage green for tags/success (#E8F5E2), charcoal (#2D2D2D) for dark panels and primary buttons. CSS variables in `styles/tokens.css`, Tailwind theme mapping in `globals.css`.

**What we'd like from you:**
1. Clone our repo and run it locally (`npm install && npm run dev` — we'll provide env credentials)
2. Pick 2-3 screens and show us a before/after of what you'd improve
3. Share your approach for the full app, estimated timeline, and pricing

We'll provide repo access, test credentials for the authenticated views, screenshots of all logged-in states, and a product walkthrough if you're interested.

Looking forward to seeing what you can do.

Best,
[Your name]

---

## What to Send Along with the Email

| Item | How |
|------|-----|
| **Repo access** | GitHub invite to the `career-advisor-bot` repo (or zip of `frontend/` folder) |
| **Test credentials** | Create a test Supabase account they can log in with, or provide staging .env values |
| **Screenshots of logged-in screens** | Zip the ~20 screenshots captured — they can't see auth'd states without credentials |
| **docs/USER_FLOW.md** | Attach — shows the full user journey including voicebot |
| **docs/FRONTEND_DEVELOPER_ASSIGNMENT.md** | Attach — shows design intent and inspiration |

---

## Specific Polish Areas (if they ask "what do you want improved?")

- **Landing page** — tighten spacing, improve hero animation, subtle scroll-triggered animations
- **Company cards** — better visual hierarchy for match %, tier badges, skill tags
- **Modals** — consistent open/close animations, polish padding and alignment
- **Empty states** — more engaging visuals for the auth-gate screens (currently just text + button)
- **Voice onboarding** — AudioVisualizer and Akira screen are barebones, need design love
- **Sidebar** — smoother transitions between active views
- **Micro-interactions** — hover states, button press feedback, loading skeletons, toast animations

---

## Scope Decisions

- **Polish existing code** — not a rebuild
- **Desktop-first** — mobile responsiveness is a later phase
- **Let them quote** — no budget mentioned, see what they come back with
