// Audit CR-14: Safari private mode + cookies-disabled browsers throw
// QuotaExceededError / SecurityError on the first localStorage /
// sessionStorage write. Every uncaught throw bubbles up to whatever
// React handler triggered it, which usually means a render boundary
// fires for what should have been a benign cache miss.
//
// These helpers wrap the standard storage API so callers get the same
// shape (value or null) regardless of the browser quirk and we don't
// need a try/catch at every call site.

import { debugLog } from './debugLog';

function getStore(kind: 'local' | 'session'): Storage | null {
  if (typeof window === 'undefined') return null;
  try {
    return kind === 'local' ? window.localStorage : window.sessionStorage;
  } catch {
    // Some browsers throw on accessing the property itself.
    return null;
  }
}

export function safeGetItem(kind: 'local' | 'session', key: string): string | null {
  const store = getStore(kind);
  if (!store) return null;
  try {
    return store.getItem(key);
  } catch {
    return null;
  }
}

export function safeSetItem(kind: 'local' | 'session', key: string, value: string): boolean {
  const store = getStore(kind);
  if (!store) return false;
  try {
    store.setItem(key, value);
    return true;
  } catch (err) {
    // Most common: QuotaExceededError (private mode) or SecurityError
    // (third-party storage blocked). Log once, let callers no-op.
    debugLog(`safeSetItem(${kind}) skipped for ${key}:`, err instanceof Error ? err.name : String(err));
    return false;
  }
}

export function safeRemoveItem(kind: 'local' | 'session', key: string): boolean {
  const store = getStore(kind);
  if (!store) return false;
  try {
    store.removeItem(key);
    return true;
  } catch {
    return false;
  }
}
