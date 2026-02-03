// frontend/lib/authGuard.ts
// Centralized authentication guard for gated actions
// Provides consistent auth checking across the application

import { Session } from '@supabase/supabase-js';

/**
 * Check if a session is authenticated (has valid access token)
 *
 * @param session - Supabase session object or null
 * @returns true if session has a valid access token
 */
export function isAuthenticated(session: Session | null): boolean {
  return Boolean(session?.access_token);
}

/**
 * Require authentication for an action
 * If not authenticated, calls the onUnauthed callback
 *
 * Usage:
 * ```typescript
 * const handleSave = () => {
 *   if (!requireAuth(session, () => showNudge('save'))) return;
 *   // ... proceed with save logic
 * };
 * ```
 *
 * @param session - Supabase session object or null
 * @param onUnauthed - Callback to execute when user is not authenticated
 * @returns true if authenticated, false otherwise
 */
export function requireAuth(
  session: Session | null,
  onUnauthed: () => void
): boolean {
  if (!isAuthenticated(session)) {
    onUnauthed();
    return false;
  }
  return true;
}

/**
 * Async version of requireAuth for async operations
 * Useful when the unauthenticated handler is async
 *
 * @param session - Supabase session object or null
 * @param onUnauthed - Async callback to execute when user is not authenticated
 * @returns true if authenticated, false otherwise
 */
export async function requireAuthAsync(
  session: Session | null,
  onUnauthed: () => Promise<void>
): Promise<boolean> {
  if (!isAuthenticated(session)) {
    await onUnauthed();
    return false;
  }
  return true;
}
