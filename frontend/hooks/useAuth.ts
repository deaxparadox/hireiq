// hooks/useAuth.ts
import { useState, useEffect } from 'react'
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

interface UseAuthReturn extends AuthState, AuthActions {}

export const useAuth = (): UseAuthReturn => {
  const [user, setUser] = useState<User | null>(null)
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    // Get initial session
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

    // Listen for auth changes
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange(async (event, session) => {
      debugLog('Auth state changed:', event)
      setSession(session)
      setUser(session?.user ?? null)
      setLoading(false)

      // SEC-4: Exchange Supabase JWT for httpOnly cookie
      try {
        if (typeof window !== 'undefined') {
          const token = session?.access_token
          await syncBackendSessionCookie(token, BACKEND_URL)
          debugLog(token ? 'SEC-4: Session cookie created successfully' : 'SEC-4: Session cookie deleted')
        }
      } catch (e) {
        debugError('Failed to sync backend session cookie:', e)
      }

      // Clear any previous errors on successful auth
      if (event === 'SIGNED_IN') {
        setError(null)
      }

      // Handle password recovery event
      if (event === 'PASSWORD_RECOVERY') {
        debugLog('Password recovery flow detected')
        // In a real app, you might want to force a redirect or set a state
        // For our modal-based flow, LandingLayout already watches ?auth=update-password
        // which matches the redirectTo in resetPassword.
      }
    })

    return () => {
      subscription.unsubscribe()
    }
  }, [])

  const signUp = async (email: string, password: string) => {
    try {
      setLoading(true)
      setError(null)
      const baseUrl = typeof window !== 'undefined' ? window.location.origin : ''
      const emailRedirectTo = `${baseUrl}/auth/login?email_confirmed=true`
      
      const { error } = await supabase.auth.signUp({
        email,
        password,
        options: {
          emailRedirectTo,
        },
      })

      if (error) {
        setError(error.message)
        return { error }
      }

      return {}
    } catch (err) {
      // P3.8: Surface the actual exception message instead of a generic one.
      // Network errors, CORS failures, and unexpected exceptions all have
      // useful messages that help diagnose what failed.
      const detail = err instanceof Error ? err.message : String(err)
      const errorMessage = `Could not complete signup: ${detail}`
      setError(errorMessage)
      return { error: { message: errorMessage } as AuthError }
    } finally {
      setLoading(false)
    }
  }

  const signIn = async (email: string, password: string) => {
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
  }

  const resetPassword = async (email: string) => {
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
  }

  const updatePassword = async (password: string) => {
    try {
      setLoading(true)
      setError(null)

      const { error } = await supabase.auth.updateUser({
        password,
      })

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
  }

  const signOut = async () => {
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
      const detail = err instanceof Error ? err.message : String(err)
      const errorMessage = `Could not sign out cleanly: ${detail}`
      setError(errorMessage)
      return { error: { message: errorMessage } as AuthError }
    } finally {
      setLoading(false)
    }
  }

  const clearError = () => {
    setError(null)
  }

  return {
    user,
    session,
    loading,
    error,
    signUp,
    signIn,
    resetPassword,
    updatePassword,
    signOut,
    clearError
  }
}