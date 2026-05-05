'use client';

/**
 * Single source of truth for the user's profile data.
 *
 * P2.3: Previously profile lived in three separate places that could (and did)
 * diverge:
 *   - `useChat` hook held a `profile` extracted from the conversation
 *   - `AppShellContext` held a `profile` passed via props
 *   - `Sidebar` fetched a `databaseProfile` independently
 *
 * If the voice agent saved data, the sidebar would still show stale values
 * until the page refreshed. Three consumers, three fetches, three caches.
 *
 * This provider gives every consumer the same instance of the profile.
 * `refresh()` re-fetches from the backend and propagates the update to all
 * subscribers in one render.
 *
 * Internally this uses SWR for request dedupe, caching, and background
 * revalidation while preserving the existing context API for consumers.
 */

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from 'react';
import { useApiQuery } from '@/hooks/useApiQuery';
import { debugError } from '@/lib/debugLog';

export type ProfileData = Record<string, unknown>;

interface ProfileContextValue {
  profile: ProfileData;
  loading: boolean;
  error: string | null;
  /** Force a refetch from the backend. Returns the new profile. */
  refresh: () => Promise<ProfileData>;
  /** Locally merge fields into the profile without hitting the network.
   *  Useful for optimistic updates after a save. The next refresh()
   *  will reconcile with the authoritative server state. */
  mergeLocal: (patch: ProfileData) => void;
}

const ProfileContext = createContext<ProfileContextValue | null>(null);

/**
 * Wrap the authenticated app in this provider once at the app shell layer.
 * The provider lazy-loads the profile on first mount.
 */
export function ProfileProvider({
  children,
  enabled = true,
}: {
  children: React.ReactNode;
  /** Set to false when the user is unauthenticated to skip the initial fetch. */
  enabled?: boolean;
}) {
  const [profile, setProfile] = useState<ProfileData>({});
  const [error, setError] = useState<string | null>(null);
  const {
    data,
    error: swrError,
    isLoading,
    mutate,
  } = useApiQuery<{ profile?: ProfileData }>(enabled ? '/user/profile' : null);

  const refresh = useCallback(async (): Promise<ProfileData> => {
    try {
      setError(null);
      const nextData = await mutate();
      const next = nextData?.profile || {};
      setProfile(next);
      return next;
    } catch (err) {
      debugError('useProfile: refresh failed', err);
      setError('Could not load your profile. Please check your connection and try again.');
      return profile;
    }
  }, [mutate, profile]);

  const mergeLocal = useCallback((patch: ProfileData) => {
    setProfile((prev) => ({ ...prev, ...patch }));
  }, []);

  useEffect(() => {
    if (!enabled) {
      setProfile({});
      return;
    }

    if (data) {
      setError(null);
      setProfile(data.profile || {});
    }
  }, [data, enabled]);

  useEffect(() => {
    if (!swrError) return;
    debugError('useProfile: refresh failed', swrError);
    setError('Could not load your profile. Please check your connection and try again.');
  }, [swrError]);

  const value: ProfileContextValue = {
    profile,
    loading: enabled && isLoading && Object.keys(profile).length === 0,
    error,
    refresh,
    mergeLocal,
  };

  return (
    <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>
  );
}

/**
 * Read the current profile and helpers. Throws if used outside a ProfileProvider.
 *
 * Components in the public landing / auth pages don't need profile data and
 * shouldn't call this hook -- the provider isn't mounted there.
 */
export function useProfile(): ProfileContextValue {
  const ctx = useContext(ProfileContext);
  if (!ctx) {
    throw new Error(
      'useProfile must be used inside a ProfileProvider (typically wraps /app/* and /admin/*)',
    );
  }
  return ctx;
}

/**
 * Optional variant that returns null instead of throwing. Useful in shared
 * components that may render in both authenticated and public contexts.
 */
export function useProfileOptional(): ProfileContextValue | null {
  return useContext(ProfileContext);
}
