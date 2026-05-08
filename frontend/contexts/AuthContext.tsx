'use client'

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react'
import { supabase } from '../lib/supabase'
import { User, Session, AuthError } from '@supabase/supabase-js'
import { debugLog, debugError } from '../lib/debugLog'
import { BACKEND_URL } from '../lib/config'
import { signOutCurrentSession, syncBackendSessionCookie } from '../lib/authSession'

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

  useEffect(() => {
    const getInitialSession = async () => {
      try {
        const { data: { session } } = await supabase.auth.getSession()
        setSession(session)
        setUser(session?.user ?? null)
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
      setLoading(false)

      try {
        if (typeof window !== 'undefined') {
          const token = session?.access_token
          await syncBackendSessionCookie(token, BACKEND_URL)
          debugLog(token ? 'SEC-4: Session cookie created successfully' : 'SEC-4: Session cookie deleted')
        }
      } catch (e) {
        debugError('Failed to sync backend session cookie:', e)
      }

      if (event === 'SIGNED_IN') {
        setError(null)

        // GDPR Art 7(1): if signup set the pending-terms flag, persist
        // acceptance now that we have an authenticated session. Server
        // sets the timestamp to prevent client backdating. Best-effort:
        // a transient failure leaves the flag in place so the next
        // SIGNED_IN retries.
        try {
          if (typeof window !== 'undefined' &&
              window.localStorage.getItem('trajectry_pending_terms_acceptance') === '1' &&
              session?.access_token) {
            const resp = await fetch(`${BACKEND_URL}/user/accept-terms`, {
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
        setError(error.message)
        return { error }
      }

      return { session: data.session }
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      const errorMessage = `Could not sign in: ${detail}`
      setError(errorMessage)
      return { error: { message: errorMessage } as AuthError }
    } finally {
      setLoading(false)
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
