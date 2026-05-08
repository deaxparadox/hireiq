/** @jest-environment jsdom */

import { renderHook, waitFor } from '@testing-library/react';
import { useChat, STORAGE_KEYS } from '../useChat';

jest.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({ session: null, loading: false }),
}));

jest.mock('@/lib/analytics', () => ({
  trackEvent: jest.fn(),
}));

describe('useChat — sessionStorage restoration preserves panel_data', () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    jest.clearAllMocks();
  });

  it('PRESERVES panel_data on bot messages when restoring a recent session', async () => {
    // Seed a recent session (within 30-min freshness window) with a bot
    // message that carries panel_data — this simulates the user having
    // chatted, gotten company cards, then navigated away.
    // Restoration only kicks in when the stored session has > 1 message
    // (otherwise the welcome path runs).
    const stored = {
      sessionId: 'persisted-session-1',
      lastActivity: new Date().toISOString(),
      messages: [
        { id: 1, type: 'user', content: 'show me fintech in amsterdam' },
        {
          id: 2,
          type: 'bot',
          content: 'Found 3 fintech companies in Amsterdam.',
          panel_data: {
            action: 'show_companies',
            companies: [
              { id: 'c1', name: 'bunq' },
              { id: 'c2', name: 'ING' },
              { id: 'c3', name: 'Mollie' },
            ],
          },
        },
      ],
    };
    sessionStorage.setItem(STORAGE_KEYS.chatSessionState, JSON.stringify(stored));

    const { result } = renderHook(() => useChat());
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    // Real assertion: bot message keeps panel_data after restore.
    // Previously panel_data was destructured away on line 81 of useChat,
    // leaving an empty bubble next to the "10 companies returned" text.
    const botMsg = result.current.messages.find((m) => m.type === 'bot' && m.id === 2);
    expect(botMsg).toBeDefined();
    expect(botMsg?.panel_data).toBeDefined();
    expect(botMsg?.panel_data?.action).toBe('show_companies');
    expect(botMsg?.panel_data?.companies).toHaveLength(3);
    expect(botMsg?.panel_data?.companies?.[0]?.name).toBe('bunq');
    expect(botMsg?.content).toBe('Found 3 fintech companies in Amsterdam.');

    // User message round-trips
    const userMsg = result.current.messages.find((m) => m.type === 'user');
    expect(userMsg?.content).toBe('show me fintech in amsterdam');
  });

  it('still flattens Gemini-style content arrays to strings on restore', async () => {
    // Backwards-compat: old messages may have content as an array of
    // {type, text} parts. The sanitizer should flatten to a string while
    // STILL preserving panel_data on the same message.
    const stored = {
      sessionId: 'sess-2',
      lastActivity: new Date().toISOString(),
      messages: [
        { id: 1, type: 'user', content: 'hi' },
        {
          id: 2,
          type: 'bot',
          content: [
            { type: 'text', text: 'Hello ' },
            { type: 'text', text: 'world' },
          ],
          panel_data: { action: 'clear' },
        },
      ],
    };
    sessionStorage.setItem(STORAGE_KEYS.chatSessionState, JSON.stringify(stored));

    const { result } = renderHook(() => useChat());
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    const msg = result.current.messages.find((m) => m.id === 2 && m.type === 'bot');
    expect(msg).toBeDefined();
    // content array flattened to string
    expect(typeof msg?.content).toBe('string');
    expect(msg?.content).toBe('Hello world');
    // panel_data preserved alongside the sanitized content
    expect(msg?.panel_data?.action).toBe('clear');
  });

  it('rejects stale sessions older than 30 minutes (falls back to welcome)', async () => {
    const oldTime = new Date(Date.now() - 31 * 60 * 1000).toISOString();
    const stored = {
      sessionId: 'stale-session',
      lastActivity: oldTime,
      messages: [
        { id: 1, type: 'user', content: 'old user msg' },
        {
          id: 2,
          type: 'bot',
          content: 'old bot reply with cards',
          panel_data: { action: 'show_companies', companies: [{ id: 'x', name: 'StaleCo' }] },
        },
      ],
    };
    sessionStorage.setItem(STORAGE_KEYS.chatSessionState, JSON.stringify(stored));

    const { result } = renderHook(() => useChat());
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    // The stale messages must NOT appear (sanity: no leak of stale content).
    const allContent = result.current.messages.map((m) => String(m.content)).join('\n');
    expect(allContent).not.toContain('old user msg');
    expect(allContent).not.toContain('old bot reply');
    expect(allContent).not.toContain('StaleCo');

    // Welcome message takes its place.
    expect(result.current.messages.length).toBeGreaterThan(0);
    expect(String(result.current.messages[0]?.content)).toMatch(/Akira/i);
  });
});
