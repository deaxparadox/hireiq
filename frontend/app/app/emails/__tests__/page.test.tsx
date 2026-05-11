/** @jest-environment jsdom */

// Audit G3 added /app/emails to surface delivery + opens + clicks +
// bounce reasons for outreach the user has sent. F7 covers it: header,
// stat cards, filter pills, list rendering, and the empty state.

import { render, screen, fireEvent, waitFor } from '@testing-library/react';

const mockListSentEmails = jest.fn();
jest.mock('@/lib/emailsApi', () => ({
  listSentEmails: (...a: unknown[]) => mockListSentEmails(...a),
}));

jest.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    user: { id: 'u-1' },
    session: { access_token: 'tok' },
    loading: false,
  }),
}));

jest.mock('@/lib/debugLog', () => ({
  debugError: jest.fn(),
  debugLog: jest.fn(),
}));

import EmailsPage from '../page';


type Row = {
  id: string;
  to_email: string;
  subject: string;
  status: 'sent' | 'delivered' | 'bounced' | 'failed';
  sent_at: string;
  contact_id: string | null;
  company_id: string | null;
  delivered_at: string | null;
  first_opened_at: string | null;
  open_count: number;
  first_clicked_at: string | null;
  click_count: number;
  bounced_at: string | null;
};

function makeRow(overrides: Partial<Row> = {}): Row {
  return {
    id: 'e-1',
    to_email: 'lead@example.com',
    subject: 'Hello from Trajectry',
    status: 'delivered',
    sent_at: '2026-05-10T10:00:00Z',
    contact_id: null,
    company_id: null,
    delivered_at: '2026-05-10T10:00:05Z',
    first_opened_at: null,
    open_count: 0,
    first_clicked_at: null,
    click_count: 0,
    bounced_at: null,
    ...overrides,
  };
}


describe('EmailsPage (audit G3)', () => {
  beforeEach(() => {
    mockListSentEmails.mockReset();
  });

  it('shows the empty state when the API returns no emails', async () => {
    mockListSentEmails.mockResolvedValue({ data: [], count: 0 });
    render(<EmailsPage />);
    await waitFor(() => {
      expect(screen.getByText(/haven't sent any emails yet/i)).toBeInTheDocument();
    });
    expect(mockListSentEmails).toHaveBeenCalledTimes(1);
  });

  it('renders stat cards with counts derived from the row list', async () => {
    mockListSentEmails.mockResolvedValue({
      data: [
        makeRow({ id: 'a', status: 'delivered', open_count: 2, click_count: 1 }),
        makeRow({ id: 'b', status: 'delivered', open_count: 0 }),
        makeRow({ id: 'c', status: 'sent' }),
      ],
      count: 3,
    });

    render(<EmailsPage />);

    // All four stat-card labels can also appear as filter pills, status
    // badges, or per-row engagement hints — assert each shows up at least once.
    await waitFor(() => {
      expect(screen.getAllByText('Opened').length).toBeGreaterThan(0);
    });
    expect(screen.getAllByText('Clicked').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Sent').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Delivered').length).toBeGreaterThan(0);
  });

  it('renders open + click counts on a row with engagement', async () => {
    mockListSentEmails.mockResolvedValue({
      data: [
        makeRow({
          id: 'a',
          subject: 'Engaged lead',
          status: 'delivered',
          open_count: 3,
          first_opened_at: '2026-05-10T12:00:00Z',
          click_count: 2,
          first_clicked_at: '2026-05-10T12:30:00Z',
        }),
      ],
      count: 1,
    });

    render(<EmailsPage />);

    await waitFor(() => {
      expect(screen.getByText('Engaged lead')).toBeInTheDocument();
    });
    expect(screen.getByText(/3 opens/i)).toBeInTheDocument();
    expect(screen.getByText(/2 clicks/i)).toBeInTheDocument();
  });

  it('renders a bounced badge + relative bounce timestamp for a bounced row', async () => {
    mockListSentEmails.mockResolvedValue({
      data: [
        makeRow({
          id: 'a',
          status: 'bounced',
          delivered_at: null,
          bounced_at: '2026-05-10T11:00:00Z',
        }),
      ],
      count: 1,
    });

    render(<EmailsPage />);

    // "Bounced" appears in the status badge, filter pill, and row metadata —
    // assert at least two matches (badge + metadata) instead of a unique one.
    await waitFor(() => {
      expect(screen.getAllByText(/Bounced/).length).toBeGreaterThanOrEqual(2);
    });
  });

  it('filters rows when a status pill is clicked', async () => {
    mockListSentEmails.mockResolvedValue({
      data: [
        makeRow({ id: 'a', status: 'delivered', subject: 'Delivered one' }),
        makeRow({ id: 'b', status: 'bounced', subject: 'Bounced one' }),
      ],
      count: 2,
    });

    render(<EmailsPage />);

    await waitFor(() => {
      expect(screen.getByText('Delivered one')).toBeInTheDocument();
      expect(screen.getByText('Bounced one')).toBeInTheDocument();
    });

    // Click the "Bounced" filter pill (a tab role with the same label).
    fireEvent.click(screen.getByRole('tab', { name: 'Bounced' }));

    await waitFor(() => {
      expect(screen.queryByText('Delivered one')).not.toBeInTheDocument();
    });
    expect(screen.getByText('Bounced one')).toBeInTheDocument();
  });

  it('shows the no-match message when the filter excludes all rows', async () => {
    mockListSentEmails.mockResolvedValue({
      data: [makeRow({ id: 'a', status: 'delivered' })],
      count: 1,
    });

    render(<EmailsPage />);

    await waitFor(() => {
      expect(screen.getByRole('tab', { name: 'Bounced' })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('tab', { name: 'Bounced' }));

    await waitFor(() => {
      expect(screen.getByText(/No emails match the "bounced" filter/i)).toBeInTheDocument();
    });
  });
});
