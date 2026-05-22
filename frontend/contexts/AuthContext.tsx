'use client'

import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react'
import { supabase } from '../lib/supabase'
import { User, Session, AuthError } from '@supabase/supabase-js'
import { debugLog, debugError } from '../lib/debugLog'
import { API_URL, BACKEND_URL } from '../lib/config'
import { signOutCurrentSession, syncBackendSessionCookie } from '../lib/authSession'
import { trackReturnSession } from '../lib/analytics'

// Track the timestamp of the last SIGNED_IN locally so we can compute
// `days_since_last_session` on the next one. Pure-client telemetry; no PII.
const LAST_SESSION_AT_KEY = 'analytics_last_session_at'
const RETURN_SESSION_FIRED_KEY = 'analytics_return_session_fired'

function fireReturnSessionOnce(): void {
  if (typeof window === 'undefined') return
  try {
    // Only fire once per browser-session so refreshes don't double-count.
    if (window.sessionStorage.getItem(RETURN_SESSION_FIRED_KEY)) return
    window.sessionStorage.setItem(RETURN_SESSION_FIRED_KEY, '1')

    const previousIso = window.localStorage.getItem(LAST_SESSION_AT_KEY)
    let daysSince: number | null = null
    if (previousIso) {
      const prev = Date.parse(previousIso)
      if (!Number.isNaN(prev)) {
        const diffMs = Date.now() - prev
        // Clamp to [0, 365] to bound cardinality in PostHog.
        daysSince = Math.max(0, Math.min(365, Math.floor(diffMs / (24 * 60 * 60 * 1000))))
      }
    }
    trackReturnSession({ days_since_last_session: daysSince })
    window.localStorage.setItem(LAST_SESSION_AT_KEY, new Date().toISOString())
  } catch {
    // Storage unavailable (private mode) — drop telemetry, don't break auth.
  }
}

interface AuthState {
  user: User | null
  session: Session | null
  loading: boolean
  error: string | null
}

interface AuthActions {
  signUp: (email: string, password: string) => Promise<{ error?: AuthError }>
  signIn: (email: string, password: string) => Promise<{ error?: AuthError; session?: Session | null }>
  resetPassword: (email: string) => Promise<{ error?: AuthError }>
  updatePassword: (password: string) => Promise<{ error?: AuthError }>
  signOut: () => Promise<{ error?: AuthError }>
  clearError: () => void
}

type AuthContextType = AuthState & AuthActions

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  // Tracks whether the first real auth event has completed. Used to distinguish
  // the initial SIGNED_IN (needs spinner) from subsequent SIGNED_IN or
  // TOKEN_REFRESHED events fired on tab return (should not unmount the app).
  const initialAuthDone = useRef(false)

  useEffect(() => {
    const getInitialSession = async () => {
      try {
        const { data: { session } } = await supabase.auth.getSession()
        setSession(session)
        setUser(session?.user ?? null)

        // Sync backend cookie before setting loading=false so the first render
        // doesn't fire API requests without a valid backend session. 5s timeout
        // ensures the app is never permanently blocked if the backend is down.
        if (session?.access_token && typeof window !== 'undefined') {
          await Promise.race([
            syncBackendSessionCookie(session.access_token, BACKEND_URL),
            new Promise<void>(resolve => setTimeout(resolve, 5000)),
          ]).catch(e => debugError('Initial session cookie sync failed:', e))
        }
      } catch (err) {
        debugError('Error getting initial session:', err)
        setError('Failed to initialize authentication')
      } finally {
        setLoading(false)
      }
    }

    getInitialSession()

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange(async (event, session) => {
      debugLog('Auth state changed:', event)
      setSession(session)
      setUser(session?.user ?? null)
      // Re-enter loading state for the initial auth sequence only
      // (e.g. INITIAL_SESSION → SIGNED_IN gap on page load).
      // TOKEN_REFRESHED and repeat SIGNED_IN events fire on tab return —
      // don't unmount the app for those. Cookie sync still runs below.
      const isSilentRefresh =
        event === 'TOKEN_REFRESHED' ||
        (event === 'SIGNED_IN' && initialAuthDone.current)

      if (event === 'SIGNED_IN' || event === 'INITIAL_SESSION') {
        initialAuthDone.current = true
      }

      if (session?.access_token && !isSilentRefresh) {
        setLoading(true)
      }

      try {
        if (typeof window !== 'undefined') {
          const token = session?.access_token
          // 5s timeout: if backend is unreachable the user still gets a UI.
          await Promise.race([
            syncBackendSessionCookie(token, BACKEND_URL),
            new Promise<void>(resolve => setTimeout(resolve, 5000)),
          ])
          debugLog(token ? 'SEC-4: Session cookie created successfully' : 'SEC-4: Session cookie deleted')
        }
      } catch (e) {
        debugError('Failed to sync backend session cookie:', e)
      } finally {
        setLoading(false)  // Cookie is ready (or timed out) — now safe to render
      }

      if (event === 'SIGNED_IN') {
        setError(null)

        // Audit G2: fire `return_session` once per browser session so we can
        // measure DAU + days-since-last-session distributions in PostHog.
        fireReturnSessionOnce()

        // GDPR Art 7(1): if signup set the pending-terms flag, persist
        // acceptance now that we have an authenticated session. Server
        // sets the timestamp to prevent client backdating. Best-effort:
        // a transient failure leaves the flag in place so the next
        // SIGNED_IN retries.
        try {
          if (typeof window !== 'undefined' &&
              window.localStorage.getItem('trajectry_pending_terms_acceptance') === '1' &&
              session?.access_token) {
            const resp = await fetch(`${API_URL}/user/accept-terms`, {
              method: 'POST',
              headers: {
                'Authorization': `Bearer ${session.access_token}`,
                'Content-Type': 'application/json',
              },
            })
            if (resp.ok) {
              window.localStorage.removeItem('trajectry_pending_terms_acceptance')
            } else {
              debugError('Failed to record terms acceptance:', resp.status)
            }
          }
        } catch (e) {
          debugError('Terms acceptance request failed:', e)
        }
      }

      if (event === 'PASSWORD_RECOVERY') {
        debugLog('Password recovery flow detected')
      }

      // Redirect to login when session expires or user signs out from another tab.
      // Supabase fires SIGNED_OUT when token refresh fails — user state is already
      // cleared above (setUser(null)), but we need an explicit redirect so the user
      // isn't silently stuck on a page that requires auth.
      if (event === 'SIGNED_OUT') {
        if (typeof window !== 'undefined') {
          const path = window.location.pathname
          const isAuthPage = path.startsWith('/auth') || path.startsWith('/employer/auth')
          const isPublicPage = path === '/' || path.startsWith('/app/chat')
          if (!isAuthPage && !isPublicPage) {
            window.location.href = path.startsWith('/employer') ? '/employer/auth/login' : '/auth/login'
          }
        }
      }
    })

    return () => {
      subscription.unsubscribe()
    }
  }, [])

  const signUp = useCallback(async (email: string, password: string) => {
    try {
      setLoading(true)
      setError(null)
      const baseUrl = typeof window !== 'undefined' ? window.location.origin : ''
      const emailRedirectTo = `${baseUrl}/auth/login?email_confirmed=true`

      const { error } = await supabase.auth.signUp({
        email,
        password,
        options: { emailRedirectTo },
      })

      if (error) {
        setError(error.message)
        return { error }
      }

      return {}
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      const errorMessage = `Could not complete signup: ${detail}`
      setError(errorMessage)
      return { error: { message: errorMessage } as AuthError }
    } finally {
      setLoading(false)
    }
  }, [])

  const signIn = useCallback(async (email: string, password: string) => {
    try {
      setLoading(true)
      setError(null)

      const { data, error } = await supabase.auth.signInWithPassword({
        email,
        password,
      })

      if (error) {
        // Login failed — no SIGNED_IN will fire, so we must clear loading here.
        setError(error.message)
        setLoading(false)
        return { error }
      }

      // On success: onAuthStateChange(SIGNED_IN) fires and owns loading state
      // from here — it sets loading=true, awaits cookie sync, then loading=false.
      // Do NOT call setLoading(false) here; that would override onAuthStateChange
      // and create a window where loading=false before the backend cookie is ready.
      return { session: data.session }
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      const errorMessage = `Could not sign in: ${detail}`
      setError(errorMessage)
      setLoading(false)
      return { error: { message: errorMessage } as AuthError }
    }
  }, [])

  const resetPassword = useCallback(async (email: string) => {
    try {
      setLoading(true)
      setError(null)
      const baseUrl = typeof window !== 'undefined' ? window.location.origin : ''
      const redirectTo = `${baseUrl}/auth/callback?next=update-password`

      const { error } = await supabase.auth.resetPasswordForEmail(email, {
        redirectTo,
      })

      if (error) {
        setError(error.message)
        return { error }
      }

      return {}
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      const errorMessage = `Could not send password reset email: ${detail}`
      setError(errorMessage)
      return { error: { message: errorMessage } as AuthError }
    } finally {
      setLoading(false)
    }
  }, [])

  const updatePassword = useCallback(async (password: string) => {
    try {
      setLoading(true)
      setError(null)

      const { error } = await supabase.auth.updateUser({ password })

      if (error) {
        setError(error.message)
        return { error }
      }

      return {}
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      const errorMessage = `Could not update password: ${detail}`
      setError(errorMessage)
      return { error: { message: errorMessage } as AuthError }
    } finally {
      setLoading(false)
    }
  }, [])

  const signOut = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)

      const { error } = await signOutCurrentSession(supabase.auth, BACKEND_URL)

      if (error) {
        setError(error.message)
        return { error }
      }

      setSession(null)
      setUser(null)
      return {}
    } catch (err) {
      // Sign-out should not surface raw network errors to the user.
      // If something unexpected happened, still clear local state and show
      // a calm message rather than "Failed to fetch".
      debugError('signOut failed unexpectedly:', err)
      setSession(null)
      setUser(null)
      const errorMessage = 'Signed out, but we had trouble contacting the server. If you see issues, refresh the page.'
      setError(errorMessage)
      return { error: { message: errorMessage } as AuthError }
    } finally {
      setLoading(false)
    }
  }, [])

  const clearError = useCallback(() => {
    setError(null)
  }, [])

  const value: AuthContextType = {
    user,
    session,
    loading,
    error,
    signUp,
    signIn,
    resetPassword,
    updatePassword,
    signOut,
    clearError,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
