/**
 * Shared app config. Use API_URL for all backend requests so production
 * can set NEXT_PUBLIC_API_URL to a remote server. Backend mounts all API
 * routes under /apiv1, so we append it when not already present.
 */
const base = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const normalized = base.replace(/\/$/, '');

export const BACKEND_URL = normalized.endsWith('/apiv1')
  ? normalized.replace(/\/apiv1$/, '')
  : normalized;

export const API_URL = normalized.endsWith('/apiv1')
  ? normalized
  : `${normalized}/apiv1`;
