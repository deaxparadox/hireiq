/**
 * Shared app config. Use API_URL for all backend requests so production
 * can set NEXT_PUBLIC_API_URL to a remote server (PRD 2.6).
 */
export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
