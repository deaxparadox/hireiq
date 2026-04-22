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
 * Why not SWR / react-query: keeping deps light. The functionality we need
 * is small enough that 80 lines of context + a fetch is clearer than a new
 * dependency. If we ever need stale-while-revalidate or background polling,
 * swap this internals out for SWR without changing the consumer API.
 */

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from 'react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

export type ProfileData = Record<string, unknown>;

interface ProfileContextValue {
  profile: ProfileData;
  loading: boolean;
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
  const [loading, setLoading] = useState<boolean>(enabled);

  // De-dupe concurrent refresh() calls so a burst of consumers doesn't
  // multiply backend load.
  const inflightRef = useRef<Promise<ProfileData> | null>(null);

  const refresh = useCallback(async (): Promise<ProfileData> => {
    if (inflightRef.current) {
      return inflightRef.current;
    }
    const promise = (async () => {
      // Only show loading spinner for the initial fetch. Subsequent refreshes
      // (e.g. after a save) are background reconciliations — setting loading=true
      // would unmount consumers that gate on it (like ProfileModal), destroying
      // form state.
      const isInitialLoad = Object.keys(profile).length === 0;
      if (isInitialLoad) setLoading(true);
      try {
        const data = await apiClient<{ profile?: ProfileData }>('/user/profile');
        const next: ProfileData = data?.profile || {};
        setProfile(next);
        return next;
      } catch (err) {
        debugError('useProfile: refresh failed', err);
        return profile;
      } finally {
        if (isInitialLoad) setLoading(false);
        inflightRef.current = null;
      }
    })();
    inflightRef.current = promise;
    return promise;
  }, [profile]);

  const mergeLocal = useCallback((patch: ProfileData) => {
    setProfile((prev) => ({ ...prev, ...patch }));
  }, []);

  // Fetch once on mount when enabled.
  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return;
    }
    void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled]);

  const value: ProfileContextValue = {
    profile,
    loading,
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
