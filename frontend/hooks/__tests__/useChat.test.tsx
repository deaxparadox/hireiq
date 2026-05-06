/** @jest-environment jsdom */

import { renderHook, waitFor } from '@testing-library/react';
import { useChat, STORAGE_KEYS } from '../useChat';

jest.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({ session: null, loading: false }),
}));

jest.mock('@/lib/analytics', () => ({
  trackEvent: jest.fn(),
}));

describe('useChat', () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    jest.clearAllMocks();
  });

  it('exposes STORAGE_KEYS for session / chat persistence contracts', () => {
    expect(STORAGE_KEYS.sessionId).toBe('career_advisor_session');
    expect(STORAGE_KEYS.chatSessionState).toBe('chat_session_state');
    expect(STORAGE_KEYS.forceNewChat).toBe('force_new_chat');
  });

  it('initializes with a welcome bot message when storage is empty', async () => {
    const { result } = renderHook(() => useChat());

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.messages.length).toBeGreaterThanOrEqual(1);
    const first = result.current.messages[0];
    expect(first?.type).toBe('bot');
    expect(String(first?.content)).toMatch(/Akira/i);
    expect(result.current.sessionId).toBeTruthy();
  });
});
