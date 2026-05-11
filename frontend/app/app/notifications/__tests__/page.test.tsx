/** @jest-environment jsdom */

// Audit D4 rebuilt /app/notifications to fetch real notifications.
// F7 covers the rendering + interactions: header badge, list items,
// mark-read on click, mark-all-read CTA. We mock the API surface so
// no network goes anywhere.

import { render, screen, fireEvent, waitFor } from '@testing-library/react';

const mockPush = jest.fn();

jest.mock('next/navigation', () => ({
  __esModule: true,
  useRouter: () => ({ push: mockPush }),
}));

const mockListNotifications = jest.fn();
const mockMarkRead = jest.fn();
const mockMarkAllRead = jest.fn();

jest.mock('@/lib/notificationsApi', () => ({
  listNotifications: (...a: unknown[]) => mockListNotifications(...a),
  markNotificationRead: (...a: unknown[]) => mockMarkRead(...a),
  markAllNotificationsRead: (...a: unknown[]) => mockMarkAllRead(...a),
}));

jest.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    user: { id: 'u-1' },
    session: { access_token: 'tok' },
    loading: false,
  }),
}));

jest.mock('@/contexts/ProfileContext', () => ({
  useProfile: () => ({ profile: {} }),
}));

jest.mock('@/lib/profileJourney', () => ({
  calculateProfileCompletion: () => 100, // no profile-completion banner
  canProceedToMatches: () => true,
}));

jest.mock('@/lib/debugLog', () => ({
  debugError: jest.fn(),
  debugLog: jest.fn(),
}));

import NotificationsPage from '../page';


function makeNotification(overrides: Partial<Record<string, unknown>> = {}) {
  return {
    id: 'n-1',
    user_id: 'u-1',
    notification_type: 'new_match' as const,
    payload: {
      saved_search_id: 'ss-1',
      saved_search_name: 'ML Roles in NL',
      match_count: 3,
      match_ids: ['c-1', 'c-2', 'c-3'],
    },
    read_at: null,
    created_at: new Date().toISOString(),
    ...overrides,
  };
}


describe('NotificationsPage (audit D4 + F7)', () => {
  beforeEach(() => {
    mockListNotifications.mockReset();
    mockMarkRead.mockReset();
    mockMarkAllRead.mockReset();
    mockPush.mockClear();
  });

  it('shows the empty state when the API returns no notifications', async () => {
    mockListNotifications.mockResolvedValue({ data: [], count: 0, limit: 50, offset: 0 });
    render(<NotificationsPage />);
    await waitFor(() => {
      expect(screen.getByText(/no notifications yet/i)).toBeInTheDocument();
    });
    expect(mockListNotifications).toHaveBeenCalledTimes(1);
  });

  it('renders a new_match notification with the saved-search name + count', async () => {
    mockListNotifications.mockResolvedValue({
      data: [makeNotification()],
      count: 1,
      limit: 50,
      offset: 0,
    });
    render(<NotificationsPage />);
    await waitFor(() => {
      expect(screen.getByText(/3 new matches for ML Roles in NL/i)).toBeInTheDocument();
    });
  });

  it('shows an unread count badge in the header when there are unread items', async () => {
    mockListNotifications.mockResolvedValue({
      data: [makeNotification({ id: 'a' }), makeNotification({ id: 'b' })],
      count: 2,
      limit: 50,
      offset: 0,
    });
    render(<NotificationsPage />);
    // Wait for fetch to land. Both notifications unread → badge "2".
    await waitFor(() => {
      // 'h1' "Notifications 2" — match the badge span.
      const heading = screen.getByRole('heading', { name: /notifications/i });
      expect(heading.textContent).toMatch(/2/);
    });
  });

  it('marks a notification read on click + navigates to matches for new_match', async () => {
    mockListNotifications.mockResolvedValue({
      data: [makeNotification()],
      count: 1,
      limit: 50,
      offset: 0,
    });
    mockMarkRead.mockResolvedValue({ updated: true });

    render(<NotificationsPage />);
    await waitFor(() => {
      expect(screen.getByText(/3 new matches/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /unread/i }));

    // The click handler awaits markNotificationRead before navigating —
    // wait for the resulting state updates to settle.
    await waitFor(() => {
      expect(mockMarkRead).toHaveBeenCalledWith('n-1');
    });
    await waitFor(() => {
      expect(mockPush).toHaveBeenCalledWith('/app/matches');
    });
  });

  it('Mark all read CTA hits the bulk endpoint', async () => {
    mockListNotifications.mockResolvedValue({
      data: [
        makeNotification({ id: 'a' }),
        makeNotification({ id: 'b' }),
      ],
      count: 2,
      limit: 50,
      offset: 0,
    });
    mockMarkAllRead.mockResolvedValue({ updated: 2 });

    render(<NotificationsPage />);
    await waitFor(() => {
      // Mark-all CTA only renders when there are unread items.
      expect(screen.getByRole('button', { name: /mark all read/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /mark all read/i }));

    await waitFor(() => {
      expect(mockMarkAllRead).toHaveBeenCalledTimes(1);
    });
  });
});
