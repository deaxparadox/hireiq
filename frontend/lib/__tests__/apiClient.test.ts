import { ApiError, apiClient } from '../apiClient';
import { getAuthHeaders } from '../authHeaders';

function jsonResponse(
  ok: boolean,
  status: number,
  body: unknown
): Response {
  const headers = new Map<string, string>(
    Object.entries({
      'content-type': 'application/json',
    }).filter(([, v]) => v != null) as [string, string][]
  );
  return {
    ok,
    status,
    headers: {
      get: (name: string) => headers.get(name.toLowerCase()) ?? null,
    },
    json: async () => body,
    text: async () => (typeof body === 'string' ? body : JSON.stringify(body)),
  } as Response;
}

describe('auth transport helpers', () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    jest.restoreAllMocks();
    jest.useRealTimers();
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

  it('retries GET on 503 then returns JSON body', async () => {
    jest.useFakeTimers();
    const fetchMock = jest
      .fn()
      .mockResolvedValueOnce(jsonResponse(false, 503, { error: 'unavailable' }))
      .mockResolvedValueOnce(jsonResponse(true, 200, { ok: true }));
    globalThis.fetch = fetchMock as typeof fetch;

    const p = apiClient<{ ok: boolean }>('/retry-test', {
      method: 'GET',
      retries: 2,
      retryDelayMs: 10,
    });

    await jest.advanceTimersByTimeAsync(20);
    const data = await p;

    expect(data).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('does not retry POST on 503 (single attempt by default)', async () => {
    jest.useFakeTimers();
    const fetchMock = jest
      .fn()
      .mockResolvedValue(jsonResponse(false, 503, { error: 'unavailable' }));
    globalThis.fetch = fetchMock as typeof fetch;

    const p = apiClient('/write', {
      method: 'POST',
      body: JSON.stringify({ a: 1 }),
      retries: undefined,
      retryDelayMs: 10,
    });

    await expect(p).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

});
