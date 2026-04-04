// hooks/useAuth.ts
import { useState, useEffect } from 'react'
import { supabase } from '../lib/supabase'
import { User, Session, AuthError } from '@supabase/supabase-js'
import { debugLog, debugError } from '../lib/debugLog'

interface AuthState {
  user: User | null
  session: Session | null
  loading: boolean
  error: string | null
}

interface AuthActions {
  signUp: (email: string, password: string) => Promise<{ error?: AuthError }>
  signIn: (email: string, password: string) => Promise<{ error?: AuthError }>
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
          if (token && typeof token === 'string' && token.trim()) {
            // Store in localStorage as backup (for backward compatibility)
            localStorage.setItem('auth_token', token)
            
            // SEC-4: Exchange JWT for httpOnly cookie
            const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || 'http://localhost:8000'
            try {
              const response = await fetch(`${backendUrl}/apiv1/auth/session`, {
                method: 'POST',
                headers: {
                  'Content-Type': 'application/json',
                },
                credentials: 'include', // Required to receive cookies
                body: JSON.stringify({ supabase_jwt: token }),
              })
              
              if (response.ok) {
                debugLog('SEC-4: Session cookie created successfully')
              } else {
                debugError('SEC-4: Failed to create session cookie:', await response.text())
              }
            } catch (cookieError) {
              debugError('SEC-4: Error creating session cookie:', cookieError)
              // Non-fatal - API calls can still use localStorage token
            }
          } else {
            localStorage.removeItem('auth_token')
            
            // SEC-4: Delete session cookie on logout
            const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || 'http://localhost:8000'
            try {
              await fetch(`${backendUrl}/apiv1/auth/session`, {
                method: 'DELETE',
                credentials: 'include',
              })
              debugLog('SEC-4: Session cookie deleted')
            } catch (deleteCookieError) {
              debugError('SEC-4: Error deleting session cookie:', deleteCookieError)
            }
          }
        }
      } catch (e) {
        debugError('Failed to update auth_token in localStorage:', e)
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
      const emailRedirectTo = `${baseUrl}/app`
      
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
      const errorMessage = 'An unexpected error occurred during signup'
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

      const { error } = await supabase.auth.signInWithPassword({
        email,
        password,
      })

      if (error) {
        setError(error.message)
        return { error }
      }

      return {}
    } catch (err) {
      const errorMessage = 'An unexpected error occurred during login'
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
      const redirectTo = `${baseUrl}/?auth=update-password`

      const { error } = await supabase.auth.resetPasswordForEmail(email, {
        redirectTo,
      })

      if (error) {
        setError(error.message)
        return { error }
      }

      return {}
    } catch (err) {
      const errorMessage = 'An unexpected error occurred during password reset request'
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
      const errorMessage = 'An unexpected error occurred during password update'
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

      const { error } = await supabase.auth.signOut()

      if (error) {
        setError(error.message)
        return { error }
      }

      return {}
    } catch (err) {
      const errorMessage = 'An unexpected error occurred during logout'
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