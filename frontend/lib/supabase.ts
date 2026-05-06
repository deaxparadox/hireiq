// lib/supabase.ts
// Browser Supabase client — uses @supabase/ssr so sessions are stored in cookies
// that middleware can read and validate with createServerClient + getUser().
import { createBrowserClient } from '@supabase/ssr';

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL!;
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!;

export const supabase = createBrowserClient(supabaseUrl, supabaseAnonKey, {
  auth: {
    // Auth callback page exchanges the PKCE code explicitly; keep URL detection off.
    detectSessionInUrl: false,
  },
});
