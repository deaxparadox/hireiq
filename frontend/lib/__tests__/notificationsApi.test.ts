/** @jest-environment jsdom */

// Audit D4 added lib/notificationsApi.ts. F7 covers it.
// We mock the apiClient so we can assert exactly what URLs +
// methods the helpers call, without spinning up a real fetch.

import {
  listNotifications,
  markNotificationRead,
  markAllNotificationsRead,
} from '../notificationsApi';

const apiClientMock = jest.fn();

jest.mock('../apiClient', () => ({
  apiClient: (...args: unknown[]) => apiClientMock(...args),
}));

describe('notificationsApi', () => {
  beforeEach(() => {
    apiClientMock.mockReset();
  });

  describe('listNotifications', () => {
    it('hits /notifications with no params when called bare', async () => {
      apiClientMock.mockResolvedValue({ data: [], count: 0, limit: 50, offset: 0 });
      await listNotifications();
      expect(apiClientMock).toHaveBeenCalledWith('/notifications', { signal: undefined });
    });

    it('builds the query string from limit + offset + unreadOnly', async () => {
      apiClientMock.mockResolvedValue({ data: [], count: 0, limit: 20, offset: 40 });
      await listNotifications({ limit: 20, offset: 40, unreadOnly: true });
      expect(apiClientMock).toHaveBeenCalledWith(
        '/notifications?limit=20&offset=40&unread_only=true',
        { signal: undefined },
      );
    });

    it('omits unread_only when false (default behaviour)', async () => {
      apiClientMock.mockResolvedValue({ data: [], count: 0, limit: 50, offset: 0 });
      await listNotifications({ limit: 10, unreadOnly: false });
      expect(apiClientMock).toHaveBeenCalledWith(
        '/notifications?limit=10',
        { signal: undefined },
      );
    });

    it('forwards the abort signal verbatim', async () => {
      apiClientMock.mockResolvedValue({ data: [], count: 0, limit: 50, offset: 0 });
      const ctrl = new AbortController();
      await listNotifications({ signal: ctrl.signal });
      expect(apiClientMock).toHaveBeenCalledWith('/notifications', { signal: ctrl.signal });
    });
  });

  describe('markNotificationRead', () => {
    it('URL-encodes the id (defence against weird chars) and uses PATCH', async () => {
      apiClientMock.mockResolvedValue({ updated: true });
      await markNotificationRead('abc/def');
      expect(apiClientMock).toHaveBeenCalledWith(
        '/notifications/abc%2Fdef/read',
        { method: 'PATCH' },
      );
    });
  });

  describe('markAllNotificationsRead', () => {
    it('POSTs the bulk endpoint with no body', async () => {
      apiClientMock.mockResolvedValue({ updated: 5 });
      const result = await markAllNotificationsRead();
      expect(apiClientMock).toHaveBeenCalledWith('/notifications/read-all', {
        method: 'POST',
      });
      expect(result).toEqual({ updated: 5 });
    });
  });
});
