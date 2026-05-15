/**
 * API response utilities — shared helpers for handling common HTTP error cases.
 */

/**
 * Check an API response for 401 (expired/invalid token) and sign the user out
 * if found. Returns the response unchanged so callers can chain normally.
 *
 * Usage:
 *   const res = await checkApiResponse(await fetch(...))
 *   if (!res.ok) { ... }
 */
export async function checkApiResponse(response: Response): Promise<Response> {
  if (response.status === 401) {
    try {
      const { supabase } = await import('@/lib/supabase')
      await supabase.auth.signOut()
    } catch {
      // If signOut fails the SIGNED_OUT handler in AuthContext will still fire
    }
    if (typeof window !== 'undefined') {
      const isAuthPage = window.location.pathname.startsWith('/auth')
      if (!isAuthPage) {
        window.location.href = '/auth/login'
      }
    }
  }
  return response
}
