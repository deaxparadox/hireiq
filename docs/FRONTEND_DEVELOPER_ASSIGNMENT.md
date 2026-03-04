# Frontend Developer Assignment: Interestink Landing Page Redesign

**Duration:** Weekend (12-16 hours)
**Stack:** Next.js 15 | React 19 | TypeScript | Tailwind CSS v4
**References:** [ctrl.xyz](https://ctrl.xyz) (tone + palette), Google.com (layout philosophy)

---

## Context

Interestink is a career intelligence platform. Users talk to a voice AI recruiter (Akira) who builds their profile, then the platform maps their skills to real companies, roles, and industries — ranked by fit.

The current landing page has 7 scrollable sections. We're replacing it with a **single-viewport, no-scroll page** — like Google. One screen, one message, one action.

> **You will NOT need a working backend.** All your work is pure frontend.

---

## Setup

```bash
cd frontend
npm install
npm run dev
# App runs at http://localhost:3000
```

**Environment variables (create `frontend/.env.local`):**
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_SUPABASE_URL=https://placeholder.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=placeholder-key
```

---

## Design Direction

### Philosophy

No scroll. No noise. The page should feel like opening a search engine — immediately clear, confident, and inviting. The user sees the headline, understands the product, and either acts or leaves. That's it.

### Color Palette (New)

Replace the current purple AI-tech palette with a warm, editorial tone:

| Token | Value | Role |
|-------|-------|------|
| `--color-background` | `#FAFAF7` | Warm off-white |
| `--color-text-primary` | `#1A1A1A` | Near-black headings |
| `--color-text-secondary` | `#6B6B6B` | Warm gray body text |
| `--color-accent` | `#2D2D2D` | Charcoal (buttons, CTAs) |
| `--color-accent-hover` | `#454545` | Lighter charcoal hover |
| `--color-highlight` | `#E8F5E2` | Soft sage green (tags, badges) |
| `--color-border` | `#E8E8E4` | Warm light gray |
| `--color-card` | `#FFFFFF` | Card backgrounds |

**Why:** Black + warm white feels professional and editorial — like a career tool, not an AI chatbot. The sage green hints at growth without screaming "tech startup."

### Typography

- **Headings:** Clean sans-serif (Inter, or system sans-serif). No serif.
- **Headline size:** Large but not oversized. Think 48-56px desktop, 32-36px mobile.
- **Body:** 16-18px, `--color-text-secondary`
- **Weight:** Headline = 600 (semibold), body = 400 (regular)

### Copy

| Element | Text |
|---------|------|
| **Headline** | Know where you stand. Find where you belong. |
| **Sub-heading** | Career intelligence that maps your skills to real opportunities — companies, roles, and industries ranked by your fit. |
| **Primary CTA** | Get Started |
| **Secondary CTA** | See how it works |

---

## Page Layout

Single viewport. No scroll (`overflow: hidden` on body for this page, or `h-screen`).

```
┌─────────────────────────────────────────────────────────┐
│                                                         │
│  Navbar:  Logo (Interestink)     [Log in]  [Get Started]│
│                                                         │
│                                                         │
│                                                         │
│              Know where you stand.                      │
│              Find where you belong.                     │
│                                                         │
│     Career intelligence that maps your skills to        │
│     real opportunities — companies, roles, and          │
│     industries ranked by your fit.                      │
│                                                         │
│          [ Get Started ]    See how it works             │
│                                                         │
│                                                         │
│                                                         │
│  ── ── ── ── ── ── ── ── ── ── ── ── ── ── ── ── ──  │
│  (optional: subtle trust line or minimal footer)        │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

**Vertical centering:** The headline block (headline + sub-heading + CTAs) should be vertically centered in the viewport, shifted slightly above true center (~40% from top) for visual balance.

**Bottom edge (optional):** A single subtle line at the bottom — either a minimal footer (`© 2026 Interestink`) or a row of muted trust indicators. Nothing heavy.

---

## Tasks

### Task 1: Single-Viewport Landing Page (Required)

**What you're building:** Replace the entire current multi-section landing page with a single-screen, no-scroll page.

**Requirements:**
- Remove or replace all existing landing sections (`HeroSection`, `HowItWorksSection`, `WhyBetterSection`, `ProductPreviewSection`, `SocialProofSection`, `FinalCTASection`)
- Page must fit exactly in one viewport — no scrollbar, no overflow
- Use `h-dvh` (dynamic viewport height) to handle mobile browser chrome correctly
- Headline + sub-heading + CTAs centered as described in the layout above
- Update `styles/tokens.css` with the new color palette
- Update `app/globals.css` `@theme inline` to map new tokens to Tailwind utilities
- **Primary CTA** ("Get Started"): Charcoal background, white text, rounded, links to `/auth/signup`
- **Secondary CTA** ("See how it works"): Text-only link with subtle underline on hover, links to `#` for now
- Subtle fade-in animation on page load (headline first, sub-heading 200ms later, CTAs 400ms later) — keep it tasteful, not flashy
- `prefers-reduced-motion`: skip animations entirely

**Evaluation criteria:**
- Pixel-perfect centering and spacing
- Correct use of `dvh` for mobile viewports
- Clean, minimal code — this is a simple page, the code should reflect that
- Responsive: looks great on 375px, 768px, and 1440px
- No leftover code from removed sections

---

### Task 2: Responsive Navbar (Required)

**What you're building:** A minimal navbar that fits the single-screen aesthetic.

**Requirements:**
- **Desktop:** Logo (left) · "Log in" text link + "Get Started" button (right)
- **Mobile (below `md`):** Logo (left) · Hamburger icon (right)
- Hamburger opens a clean overlay with: Log in, Get Started
- Navbar should be transparent (no background) since the page is a single viewport — no glass/blur effect needed
- Close on tap outside or X button
- Body scroll lock when menu is open (even though page doesn't scroll, this prevents elastic bounce on iOS)
- `z-50` for navbar, `z-[60]` for mobile overlay
- Accessible: `aria-expanded`, `aria-controls`, focus trap in open menu

**Evaluation criteria:**
- Clean, minimal design consistent with the page
- Smooth open/close transitions (300ms ease-out open, 200ms ease-in close)
- Accessible markup
- No visual shift when menu opens

---

### Task 3: Auth Pages Visual Redesign (Required)

**What you're building:** Login and signup pages that match the new warm, editorial design system.

**Requirements:**
- Split layout: left side = decorative panel (warm gradient or abstract illustration + a short tagline), right side = form
- Use the new color palette — charcoal buttons, warm off-white background, sage green accents
- Smooth focus states on inputs (charcoal border + subtle shadow)
- Show/hide password toggle
- Password strength indicator on signup (visual bar: weak/medium/strong)
- Subtle entrance animation on page load
- Mobile: stack vertically (decorative panel becomes a compact header)

**Evaluation criteria:**
- Visually polished and consistent with the new brand direction
- Responsive without breaking
- Accessible form labels and error states
- Clean TypeScript, no inline styles

---

### Task 4: "How it works" Expandable Section (Stretch)

**What you're building:** When the user clicks "See how it works," a smooth reveal shows a 3-step explainer — without leaving the page.

**Requirements:**
- Clicking "See how it works" smoothly expands a section below the CTA area (push content down or overlay)
- 3 steps displayed horizontally (desktop) or stacked (mobile):
  1. **Talk to Akira** — "Have a 5-minute conversation with our AI recruiter."
  2. **Get your map** — "See your skills, matching industries, and top companies."
  3. **Take action** — "Apply with confidence. Know your fit before you click."
- Each step: icon + title + one-line description
- Clicking again or pressing Escape collapses it
- Animation: 400ms ease-out expand, 300ms ease-in collapse
- Should still fit within viewport (or allow minimal scroll when expanded)

**Evaluation criteria:**
- Smooth expand/collapse animation
- Doesn't break the single-viewport feel when collapsed
- Accessible: keyboard navigable, `aria-expanded`
- Clean component structure

---

## Files You Should Touch

| File | Action |
|------|--------|
| `styles/tokens.css` | Update color palette |
| `app/globals.css` | Update `@theme inline` Tailwind mapping |
| `app/page.tsx` | Replace with single-viewport layout |
| `components/landing/Navbar.tsx` | Redesign with mobile support |
| `components/landing/HeroSection.tsx` | Replace with centered headline block |
| `app/auth/login/page.tsx` | Visual redesign |
| `app/auth/signup/page.tsx` | Visual redesign |
| `styles/animations.css` | Add fade-in keyframes if needed |

**Do not modify:** `hooks/`, `lib/`, `contexts/`, `components/chat/`, `components/sidebar/`, or any backend files.

You may delete unused landing components (`WhyBetterSection`, `ProductPreviewSection`, `SocialProofSection`, `FinalCTASection`, `HowItWorksSection`, `ScrollAnimationObserver`, `MockUIVisual`) or leave them — your call.

---

## Submission

1. Branch from provided code: `feature/landing-redesign-<your-name>`
2. Commit frequently with clear messages
3. Tasks 1-3 are required. Task 4 is a bonus.
4. No new dependencies unless justified in a commit message
5. Include a brief `NOTES.md` explaining: what you completed, design decisions, what you'd improve with more time

---

## Evaluation Rubric

| Criteria | Weight | What We Look For |
|----------|--------|-----------------|
| **Visual Design** | 30% | Clean, minimal, warm — matches the brief. Not generic, not AI-startup cliche. |
| **Code Quality** | 25% | Clean TypeScript, proper component structure, no `any` types, minimal code for a minimal page |
| **Responsive** | 20% | Perfect on 375px, 768px, 1440px. Correct `dvh` usage. |
| **Accessibility** | 15% | Semantic HTML, ARIA, keyboard navigation, focus management |
| **Animation** | 10% | Subtle, tasteful, 60fps, `prefers-reduced-motion` respected |

**Scoring:**
- Tasks 1-3 completed well = **Strong hire signal**
- Tasks 1-3 + Task 4 = **Exceptional**
- Partial completion = **Evaluated on quality of what was delivered**

---

## Figma Design Prompt

Use this prompt to generate all screens for the Interestink app. Design each screen as a separate frame at 1440x900 (desktop) and 375x812 (mobile).

```
Design the complete screen set for "Interestink" — a career intelligence platform where users talk to a voice AI recruiter, build their profile, and get matched with companies ranked by fit.

---

GLOBAL DESIGN SYSTEM

Color palette:
- Background: #FAFAF7 (warm off-white)
- Dark panels: #2D2D2D (charcoal — used for left panels on auth pages, sidebar)
- Text primary: #1A1A1A (near-black, headings)
- Text secondary: #6B6B6B (warm gray, body)
- Button primary: #2D2D2D background, #FFFFFF text
- Button hover: #454545
- Accent/highlight: #E8F5E2 (soft sage green — badges, tags, success states)
- Borders: #E8E8E4
- Card background: #FFFFFF

Typography: Inter (or clean sans-serif). Headings weight 600, body weight 400. No serif fonts.

Vibe: Professional, editorial, confident. NOT a typical AI/tech startup. Think ctrl.xyz meets Google — warm whites, strong typography, breathing room. No gradients, no abstract blobs, no floating shapes.

---

SCREEN 1: LANDING PAGE (Desktop 1440x900)

Single-viewport, no-scroll. Like Google — one screen, one message.

- Navbar: "Interestink" logo (left) · "Manual / Agent" toggle switch (center) · "Log in" text link + "Signup" charcoal button (right)
- Center content (shifted ~40% from top, not dead center):
  - Headline: "Know where you stand. Find where you belong." (48-56px, semibold, #1A1A1A)
  - Sub-heading: "Career intelligence that maps your skills to real opportunities — companies, roles, and industries ranked by your fit." (16-18px, #6B6B6B, max-width ~600px)
  - Two CTAs side by side in a pill/toggle style container:
    - "Explore" — charcoal filled button (left)
    - "Personalize" — outlined/light button (right)
- Footer (pinned to bottom, dark #2D2D2D background, compact two-row):
  - Row 1: "Interestink" logo (left) · nav links "Discover  Pricing  Help" (left, after logo) · social icons LinkedIn, X, Instagram (right)
  - Row 2: "Terms  Privacy  Security" (left, smaller, muted text)
  - Compact padding (py-4), text is light gray/white on dark background
- Maximum whitespace in the main content area above the footer.

SCREEN 1B: LANDING PAGE (Mobile 375x812)
- Same content, full-width
- Navbar: logo (left) · hamburger (right)
- Headline smaller (32-36px)
- CTAs stack vertically or stay as pill toggle

---

SCREEN 2: LOGIN PAGE (Desktop 1440x900)

50/50 split layout:

Left panel (dark, #2D2D2D):
- Large headline: "Welcome back to your career journey" (white, 36-40px, semibold)
- Body text: "Continue discovering opportunities that match your unique skills and aspirations." (white, 16px, opacity 0.8)
- Vertically centered, left-aligned with generous padding

Right panel (light, #FAFAF7):
- Top: "Interestink" logo (left) · "Don't have an account? Sign up" (right, "Sign up" is bold link)
- Form (centered vertically):
  - Page title: "Log in" (32-40px, semibold)
  - Subtitle: "Enter your credentials to access your account" (16px, #6B6B6B)
  - Email input (full width, minimal border, rounded)
  - Password input with show/hide toggle
  - Row: "Remember me" checkbox (left) · "Forgot password?" link (right)
  - "Log in" button (full width, charcoal, white text, rounded, generous height)

SCREEN 2B: LOGIN (Mobile 375x812)
- Stack vertically: small dark header bar with tagline → form below

---

SCREEN 3: SIGNUP PAGE (Desktop 1440x900)

50/50 split layout:

Left panel (dark, #2D2D2D):
- Headline: "Start your career intelligence journey" (white, 36-40px)
- Body: "Join professionals who are discovering their perfect career fit." (white, 16px, opacity 0.8)
- 3 value props with green checkmark icons (#E8F5E2):
  - "Skills mapped to real opportunities"
  - "Companies ranked by your fit"
  - "Personalized career intelligence"

Right panel (light, #FAFAF7):
- Top: "Interestink" logo (left) · "Already have an account? Log in" (right)
- Form (centered vertically):
  - Page title: "Create account" (32px, semibold)
  - Subtitle: "Get started with your free account" (16px, #6B6B6B)
  - Full name input
  - Email input
  - Password input with show/hide toggle
  - "I agree to the Terms of Service and Privacy Policy" checkbox
  - "Create account" button (full width, charcoal)

SCREEN 3B: SIGNUP (Mobile 375x812)
- Stack vertically

---

SCREEN 4: VOICEBOT ONBOARDING (Desktop 1440x900)

Full-screen voice conversation with Akira, the AI recruiter. This appears after a new user signs up.

- Clean, focused layout — no sidebar, no distractions
- Center of screen: Large audio visualizer / waveform animation (representing the voice conversation)
- Above visualizer: "Akira" name label + "Career Advisor" subtitle
- Below visualizer: Live transcript of the conversation (scrolling text, 2-3 recent lines visible)
- Bottom: Muted mic/unmute button + "End conversation" text link
- Optional: subtle progress indicator (e.g., "Getting to know you..." → "Understanding your goals..." → "Mapping your skills...")
- Background: #FAFAF7
- Visualizer accent: subtle use of #E8F5E2 sage green in the waveform

SCREEN 4B: VOICEBOT (Mobile 375x812)
- Same layout, full screen, visualizer scales down

---

SCREEN 5: MAIN APP — EXPLORE VIEW (Desktop 1440x900)

Sidebar + main content layout:

Left sidebar (narrow, ~60px collapsed or ~240px expanded, dark #2D2D2D):
- Top: "Interestink" logo
- Nav items (icon + label):
  - Explore (compass icon) — ACTIVE
  - Matches (sparkles icon)
  - Saved (building icon)
  - Tracking (list icon)
- Bottom: Profile (user icon) · Settings (gear icon) · Log out

Main content area (#FAFAF7):
- Chat interface
- Top: conversation title or context breadcrumb
- Center: message history — user messages (right-aligned, subtle charcoal bg) and AI messages (left-aligned, white card with border)
- Bottom: Chat input bar (full width, rounded, placeholder: "Ask about companies, roles, industries...")
- When companies are returned: right side panel slides in showing company cards

SCREEN 5B: EXPLORE (Mobile 375x812)
- Sidebar becomes bottom tab bar
- Chat takes full screen
- Company panel opens as full-screen overlay

---

SCREEN 6: MAIN APP — MATCHES VIEW (Desktop 1440x900)

Same sidebar layout as Explore, but Matches is active.

Main content:
- Header: "Your Matches" title + subtitle "Companies ranked by your fit" + filter controls
- Company cards in a grid or list:
  - Each card: Company name, tier badge (A/B/C), match percentage (prominent, large), top matching skills as tags (#E8F5E2 background), active job count, one-line "Why this works" explanation
  - Tier A cards slightly more prominent (subtle border or highlight)
- Cards sorted by match percentage within each tier group

SCREEN 6B: MATCHES (Mobile 375x812)
- Single column card list
- Compact cards

---

SCREEN 7: MAIN APP — SAVED COMPANIES (Desktop 1440x900)

Same sidebar, Saved is active.

Main content:
- Kanban board with 4 columns:
  - Interested | Applied | Interviewing | Offer
- Each column has company cards (compact: name, tier badge, match %)
- Drag-and-drop visual affordance (subtle shadow on drag)
- Empty state: "Save companies from Explore or Matches to track them here"

---

SCREEN 8: MAIN APP — PROFILE MODAL (overlay)

Modal overlay on top of any app view:
- Semi-transparent backdrop
- Large modal (80% viewport width, max 900px):
  - Header: "Your Profile" + close (X) button
  - Tab bar: Essential | Career Priorities | Resume | Preferences
  - Form fields relevant to each tab
  - Footer: "Save changes" charcoal button + "Cancel" text link
- Uses the same form styling as auth pages (minimal inputs, charcoal buttons)

---

DESIGN NOTES:
- All screens use the same color palette and typography
- Transitions between screens should feel smooth and intentional
- The app feels warm and professional, not cold and techy
- Whitespace is a feature, not a bug — let things breathe
- Interactive states: hover (#454545 for buttons), focus (charcoal border + subtle shadow on inputs), active (#E8F5E2 for selected nav items or tags)
```
