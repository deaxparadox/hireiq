// frontend/lib/debugLog.ts
// Gated logging utility — only outputs in development mode

const isDev = process.env.NODE_ENV === 'development';

export function debugLog(...args: unknown[]) {
  if (isDev) console.log(...args);
}

export function debugError(...args: unknown[]) {
  if (isDev) console.error(...args);
}

export function debugWarn(...args: unknown[]) {
  if (isDev) console.warn(...args);
}
