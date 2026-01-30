# Plan: Show Initial Matches at Top of Chat

**Status:** Planned
**Created:** January 29, 2026

## Goal

When user opens Explore/Chat, immediately show 5-6 top matches based on their profile BEFORE any conversation, then show Akira's intro prompting them to explore more.

## Inspiration

- **JackandJill.ai** - Shows job matches inline in chat interface
- **Netflix/Spotify** - Personalized recommendations on load before search
- **LinkedIn Jobs** - "Jobs you might like" cards at top

## Current State

- Chat shows landing page with heading + input when no messages
- Companies only appear AFTER user sends a message
- `/api/companies/matches` endpoint exists (profile-based matching)
- DiscoverModal is separate for browsing matches
- Both use same `OpportunityCard` component

## Proposed Flow

```
User opens Explore/Chat
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│  [5-6 profile-based matches - horizontal scroll]            │
│                                                             │
│  🐱 Akira                                                   │
│  "Here are some matches based on your profile!              │
│   Want to explore more? Just ask me anything."              │
│                                                             │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ Chat input                                              ││
│  └─────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
        │
        ▼ (user sends message)
┌─────────────────────────────────────────────────────────────┐
│  Normal chat flow with inline companies                     │
└─────────────────────────────────────────────────────────────┘
```

## Files to Modify

### 1. `frontend/hooks/useChat.ts`

Add state and fetch function for initial matches:

```typescript
// New state
const [initialMatches, setInitialMatches] = useState<Company[]>([]);
const [initialMatchesLoading, setInitialMatchesLoading] = useState(false);

// New function - call after initializeConversation
const fetchInitialMatches = async () => {
  if (!session?.access_token) return;
  setInitialMatchesLoading(true);
  try {
    const response = await fetch(
      `${API_URL}/api/companies/matches?limit=6`,
      { headers: getAuthHeaders() }
    );
    if (response.ok) {
      const data = await response.json();
      setInitialMatches(data.companies || []);
    }
  } finally {
    setInitialMatchesLoading(false);
  }
};

// Export new state
return { ...existing, initialMatches, initialMatchesLoading };
```

### 2. NEW: `frontend/components/chat/InitialMatchesSection.tsx`

Horizontal scrollable row of match cards OR empty state prompt:

```typescript
interface Props {
  matches: Company[];
  isLoading: boolean;
  hasProfile: boolean;  // determines which empty state to show
  onSave: (company: Company) => void;
  onCompleteProfile: () => void;  // opens ProfileModal
  savedCompanyIds: string[];
}

// IF loading → Show skeleton cards
// IF has matches → Horizontal scroll of OpportunityCards
// IF no profile → Show bordered empty state with "Complete Profile" CTA
// IF profile but no matches → Show "No matches yet, try exploring!"
```

### 3. `frontend/components/chat/ChatInterface.tsx`

Integrate matches above landing content:

```jsx
{!hasMessages && (
  <div className="landing-page-container">
    {/* NEW: Initial Matches Section */}
    <InitialMatchesSection
      matches={initialMatches}
      isLoading={initialMatchesLoading}
      hasProfile={hasProfile}
      onSave={handleSaveCompany}
      onCompleteProfile={() => setShowProfileModal(true)}
      savedCompanyIds={savedCompanyIds}
    />

    <div className="landing-content">
      {/* Akira avatar + contextual intro */}
      <div className="flex items-center gap-3 mb-4">
        <div className="avatar">🐱</div>
        <span>Akira</span>
      </div>

      {initialMatches.length > 0 ? (
        <>
          <h1>Here are some matches based on your profile!</h1>
          <p>Want to explore more? Just ask me anything.</p>
        </>
      ) : (
        <>
          <h1>InterestInk</h1>
          <p>Discover companies personalized for you</p>
        </>
      )}

      {/* Chat input - unchanged */}
    </div>
  </div>
)}
```

### 4. `frontend/app/globals.css`

Add horizontal scroll styles:

```css
.scrollbar-hide {
  -ms-overflow-style: none;
  scrollbar-width: none;
}
.scrollbar-hide::-webkit-scrollbar {
  display: none;
}
```

## Edge Cases

### With Profile (Happy Path)

```
┌─────────────────────────────────────────┐
│ [Match 1] [Match 2] [Match 3] [Match 4] │  ← Horizontal scroll
└─────────────────────────────────────────┘
🐱 Akira: "Here are matches based on your profile!"
[Chat input available]
```

### Without Profile / Unauthenticated (Prompt State)

```
┌─────────────────────────────────────────┐
│  ╭───────────────────────────────────╮  │
│  │ Want instant matches?             │  │  ← Bordered empty state
│  │ Complete your profile to see      │  │
│  │ personalized recommendations.     │  │
│  │              [Complete Profile]   │  │
│  ╰───────────────────────────────────╯  │
└─────────────────────────────────────────┘
🐱 Akira: "Hi! Feel free to explore companies..."
[Chat input still available]
```

### Other Edge Cases

- **No matches found:** Show "No matches yet, try exploring!"
- **API error:** Silently show empty state, don't block chat

## Why This Won't Break Anything

| Component | Impact |
|-----------|--------|
| Matches section (DiscoverModal) | ❌ Untouched - uses `/api/companies/browse` |
| Chat flow | ❌ Untouched - just adding section at top |
| API endpoints | ❌ Untouched - reusing existing `/api/companies/matches` |
| OpportunityCard | ❌ Untouched - reusing as-is |

## Verification

1. Start frontend: `cd frontend && npm run dev`
2. Start backend: `cd backend && source venv/bin/activate && python main.py`
3. Log in with a user that has profile data
4. Navigate to Explore - should see 5-6 matches immediately
5. Verify Akira intro message is contextual
6. Send a message - matches section should disappear, normal chat flow
7. Test with unauthenticated user - should see empty state with CTA
8. Test with incomplete profile - should see prompt to complete profile
9. Verify Matches section (sidebar) still works independently
