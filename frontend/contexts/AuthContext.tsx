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
const FRONTEND_AUTH_MARKER_COOKIE = 'ta_auth'

function syncFrontendAuthMarker(isAuthenticated: boolean) {
  if (typeof document === 'undefined') return

  const secure = window.location.protocol === 'https:' ? '; Secure' : ''
  if (isAuthenticated) {
    document.cookie = `${FRONTEND_AUTH_MARKER_COOKIE}=1; Path=/; Max-Age=${7 * 24 * 60 * 60}; SameSite=Lax${secure}`
  } else {
    document.cookie = `${FRONTEND_AUTH_MARKER_COOKIE}=; Path=/; Max-Age=0; SameSite=Lax${secure}`
  }
}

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
        syncFrontendAuthMarker(Boolean(session?.access_token))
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
          syncFrontendAuthMarker(Boolean(token))
          debugLog(token ? 'SEC-4: Session cookie created successfully' : 'SEC-4: Session cookie deleted')
        }
      } catch (e) {
        debugError('Failed to sync backend session cookie:', e)
      }

      if (event === 'SIGNED_IN') {
        setError(null)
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
      syncFrontendAuthMarker(false)
      return {}
    } catch (err) {
      // Sign-out should not surface raw network errors to the user.
      // If something unexpected happened, still clear local state and show
      // a calm message rather than "Failed to fetch".
      debugError('signOut failed unexpectedly:', err)
      setSession(null)
      setUser(null)
      syncFrontendAuthMarker(false)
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
