// Re-export from AuthContext — all auth state is now managed by a single provider
// instead of duplicated per-component. This keeps all existing imports working.
export { useAuth } from '../contexts/AuthContext'
