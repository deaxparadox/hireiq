# Interestink — User Flow

**Last updated:** 2026-02-25
**Version:** 2.0 (with voicebot onboarding)

---

## Flow Diagram

```
                         ┌─────────────────────┐
                         │    Landing Page      │
                         │                      │
                         │  "Know where you     │
                         │   stand. Find where  │
                         │   you belong."       │
                         │                      │
                         │ [Explore] [Personalize]│
                         └───┬──────────┬───────┘
                             │          │
                    ─────────┘          └──────────
                   │                               │
                   ▼                               ▼
         ┌─────────────────┐            ┌─────────────────────┐
         │    Explore       │            │   Auth Gate          │
         │  (no login)      │            │   Already logged in? │
         │                  │            └───┬─────────┬───────┘
         │  Goes directly   │                │         │
         │  to /app with    │              Yes         No
         │  Explore active  │                │         │
         │  in sidebar      │                │         ▼
         │                  │                │   ┌────────────────┐
         │  User can chat,  │                │   │  Login / Signup │
         │  search companies│                │   │  page           │
         │  without profile │                │   └──┬─────────┬───┘
         └─────────────────┘                │      │         │
                                            │    Login    Signup
                                            │      │         │
                                            │      │         ▼
                                            │      │   ┌──────────────────┐
                                            │      │   │  Voicebot Page   │
                                            │      │   │  (Akira)         │
                                            │      │   │                  │
                                            │      │   │  2-way voice     │
                                            │      │   │  conversation    │
                                            │      │   │                  │
                                            │      │   │  Saves to:       │
                                            │      │   │  - user_profiles │
                                            │      │   │  - user_assessments│
                                            │      │   └────────┬─────────┘
                                            │      │            │
                                            ▼      ▼            ▼
                                      ┌──────────────────────────┐
                                      │     Matches View         │
                                      │     (/app — sidebar)     │
                                      │                          │
                                      │  Companies ranked by fit │
                                      │  based on profile data   │
                                      └──────────────────────────┘
```

---

## Screen-by-Screen Flow

### 1. Landing Page (`/`)

Single-viewport, no-scroll page.

| Element | Detail |
|---------|--------|
| Navbar | Logo · Manual/Agent toggle · Log in · Signup |
| Headline | "Know where you stand. Find where you belong." |
| Sub-heading | "Career intelligence that maps your skills to real opportunities — companies, roles, and industries ranked by your fit." |
| Primary CTA | **Explore** — charcoal filled button |
| Secondary CTA | **Personalize** — outlined/text button |
| Footer | "© 2026 Interestink" |

**CTA behavior:**
- **Explore** → `/app` with Explore (chat) active in sidebar. No login required.
- **Personalize** → Check auth. If logged in → Matches. If not → Login/Signup.

---

### 2. Auth Pages

#### 2a. Login (`/auth/login`)

Split layout:
- **Left panel (dark):** Tagline — "Welcome back to your career journey" + supporting text
- **Right panel (light):** Login form — Email, Password, Remember me, Forgot password, Log in button
- **Top right:** "Don't have an account? **Sign up**"

**After login:** → Matches view (`/app` with matches active)

#### 2b. Signup (`/auth/signup`)

Split layout:
- **Left panel (dark):** Tagline — "Start your career intelligence journey" + 3 value props with checkmarks
- **Right panel (light):** Signup form — Full name, Email, Password, Terms checkbox, Create account button
- **Top right:** "Already have an account? **Log in**"

**After signup:** → Voicebot onboarding (Akira)

---

### 3. Voicebot Onboarding (New users only)

Full-screen voice conversation with Akira, the AI recruiter.

| Element | Detail |
|---------|--------|
| Agent | Akira (voice-first, real-time via LiveKit) |
| Duration | ~5 minutes |
| What it collects | Career background, target roles, skills, preferences, priorities |
| Data saved to | `user_profiles` table (profile data) + `user_assessments` table (capability scores) |
| Tech | LiveKit WebSocket, OpenAI Realtime voice model |
| Auth | Uses authenticated user's UUID as participant identity |

**After conversation completes:** → Matches view automatically. No profile form shown in between.

---

### 4. Main App (`/app`)

Sidebar-driven navigation with the following items:

| Sidebar Item | View | Description |
|-------------|------|-------------|
| **Explore** | Chat interface | AI chat for searching companies, asking questions. Works without login. |
| **Matches** | Company matches | Companies ranked by fit based on profile. Requires profile data. |
| **Saved** | Saved companies kanban | Companies the user has bookmarked/saved, organized by status. |
| **Tracking** | Application tracker | Track job applications and their status. |
| **Profile** | Profile modal | View and edit profile data (form with tabs). Available anytime via sidebar. |

#### 4a. Explore (Chat)

- Default view when clicking "Explore" from landing
- Full chat interface with AI advisor
- Can search companies by industry, role, skills, location
- Companies appear in side panel
- Works for both logged-in and anonymous users

#### 4b. Matches

- Default view after login (returning user) or after voicebot (new user)
- Shows companies ranked by interview probability and skill match
- Grouped by tier: A (jobs for you), B (jobs using your skills), C (companies to explore)
- Each card shows: company name, tier badge, match %, matching skills, active jobs, "why this works"

#### 4c. Saved Companies

- Kanban board for saved companies
- Columns: Interested → Applied → Interviewing → Offer
- Drag-and-drop between columns

#### 4d. Tracking

- Application tracking modal
- Status updates, notes, reminders

#### 4e. Profile

- Opens ProfileModal from sidebar
- Tabbed form: Essential, Career Priorities, Resume, etc.
- Users can always edit their profile here after the initial voicebot onboarding
- Profile changes reflect in Matches ranking

---

## Key Routing Rules

| Scenario | Destination |
|----------|-------------|
| Click "Explore" on landing | `/app` → Explore (chat) active |
| Click "Personalize" on landing (not logged in) | `/auth/login` or `/auth/signup` |
| Click "Personalize" on landing (logged in) | `/app` → Matches active |
| New user completes signup | Voicebot onboarding → Matches |
| Returning user logs in | `/app` → Matches active |
| User clicks Profile in sidebar | Opens ProfileModal (form) |

---

## Data Flow

```
New User Signup
    │
    ▼
Voicebot (Akira) conversation
    │
    ├── Saves profile → user_profiles (Supabase)
    │     (name, target_role, skills, education, preferences, etc.)
    │
    └── Saves assessment → user_assessments (Supabase)
          (8 capability scores from conversation analysis)
    │
    ▼
Matches View
    │
    ├── Reads user_profiles → skill matching, industry mapping
    ├── Reads user_assessments → capability scoring
    └── Queries companies → ranked by interview probability
```

---

## Manual vs Agent Toggle

The landing page navbar has a "Manual / Agent" toggle:
- **Manual** — User fills profile via the form (ProfileModal tabs)
- **Agent** — User talks to Akira (voicebot) who fills the profile through conversation

Both paths end at the same destination: Matches view with a populated profile.
