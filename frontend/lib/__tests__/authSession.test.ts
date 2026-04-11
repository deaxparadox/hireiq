import { signOutCurrentSession, syncBackendSessionCookie } from '../authSession';

describe('auth session helpers', () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    jest.restoreAllMocks();
  });

  it('deletes backend session cookie when no token is provided', async () => {
    const fetchMock = jest.fn().mockResolvedValue({
      ok: true,
      text: async () => '',
    });
    globalThis.fetch = fetchMock as typeof fetch;

    await syncBackendSessionCookie(null, 'https://api.example.com');

    expect(fetchMock).toHaveBeenCalledWith(
      'https://api.example.com/apiv1/auth/session',
      expect.objectContaining({
        method: 'DELETE',
        credentials: 'include',
      })
    );
  });

  it('uses Supabase local sign-out scope and clears backend cookie', async () => {
    const signOut = jest.fn().mockResolvedValue({ error: null });
    const fetchMock = jest.fn().mockResolvedValue({
      ok: true,
      text: async () => '',
    });
    globalThis.fetch = fetchMock as typeof fetch;

    const result = await signOutCurrentSession(
      { signOut },
      'https://api.example.com'
    );

    expect(signOut).toHaveBeenCalledWith({ scope: 'local' });
    expect(fetchMock).toHaveBeenCalledWith(
      'https://api.example.com/apiv1/auth/session',
      expect.objectContaining({
        method: 'DELETE',
        credentials: 'include',
      })
    );
    expect(result).toEqual({ error: null });
  });
});
