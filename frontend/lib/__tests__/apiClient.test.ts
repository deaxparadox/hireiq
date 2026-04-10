import { apiClient } from '../apiClient';
import { getAuthHeaders } from '../authHeaders';

describe('auth transport helpers', () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    jest.restoreAllMocks();
  });

  it('does not attach authorization headers from shared auth helpers', () => {
    window.localStorage.setItem('auth_token', 'stale-token');

    expect(getAuthHeaders({ 'X-Test': '1' })).toEqual({ 'X-Test': '1' });
  });

  it('sends cookies and strips bearer headers in apiClient', async () => {
    const fetchMock = jest.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: {
        get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null),
      },
      json: async () => ({ ok: true }),
      text: async () => '',
    });
    globalThis.fetch = fetchMock as typeof fetch;

    await apiClient('/user/profile', {
      method: 'GET',
      headers: {
        Authorization: 'Bearer stale-token',
        'X-Test': '1',
      },
    });

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/apiv1/user/profile',
      expect.objectContaining({
        method: 'GET',
        credentials: 'include',
        headers: {
          'X-Test': '1',
        },
      })
    );
  });
});
