/** @jest-environment jsdom */

import { render, screen, fireEvent } from '@testing-library/react';
import Sidebar from '../Sidebar';

const mockPush = jest.fn();
let mockPathname = '/app/chat';

// Next.js navigation
jest.mock('next/navigation', () => ({
  __esModule: true,
  usePathname: () => mockPathname,
  useRouter: () => ({ push: mockPush, back: jest.fn(), replace: jest.fn() }),
}));

jest.mock('next/link', () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const MockLink = ({ children, href, ...rest }: any) => (
    <a href={typeof href === 'string' ? href : '#'} {...rest}>{children}</a>
  );
  MockLink.displayName = 'MockLink';
  return { __esModule: true, default: MockLink };
});

jest.mock('next/image', () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const MockImage = ({ alt, ...rest }: any) => <img alt={alt || ''} {...rest} />;
  MockImage.displayName = 'MockImage';
  return { __esModule: true, default: MockImage };
});

jest.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    user: { id: 'u1', email: 'u@b.co' },
    session: null,
    loading: false,
    signOut: jest.fn(),
  }),
}));

jest.mock('@/contexts/ProfileContext', () => ({
  useProfile: () => ({
    profile: {}, // empty object — Sidebar's calculateProfileCompletion does Object.entries(profile)
    loading: false,
    refresh: jest.fn(),
    update: jest.fn(),
  }),
}));

jest.mock('@/components/ui/Toast', () => ({
  useToast: () => ({ toast: jest.fn() }),
}));

jest.mock('@/lib/apiClient', () => ({
  apiClient: jest.fn(),
  ApiError: class ApiError extends Error {},
  isApiAbortError: jest.fn(),
}));

jest.mock('@/lib/profileJourney', () => ({
  getAppEntryRoute: () => '/app/chat',
  canProceedToMatches: () => true,
  // Sidebar.tsx:204 calls calculateProfileCompletion(profile) — without this
  // mock the import resolves to undefined and the Sidebar render throws
  // "TypeError: profileJourney_1.calculateProfileCompletion is not a function".
  calculateProfileCompletion: () => 50,
}));

jest.mock('@/lib/debugLog', () => ({
  debugLog: jest.fn(),
  debugError: jest.fn(),
}));

describe('Sidebar — Explore button navigation behavior', () => {
  beforeEach(() => {
    mockPush.mockClear();
  });

  it('calls onNewChat when already on /app/chat (intentional reset)', () => {
    mockPathname = '/app/chat';
    const onNewChat = jest.fn();

    render(<Sidebar sessionId="s1" onNewChat={onNewChat} />);

    const exploreBtn = screen.getByRole('button', { name: /explore/i });
    fireEvent.click(exploreBtn);

    expect(onNewChat).toHaveBeenCalledTimes(1);
    expect(mockPush).not.toHaveBeenCalled();
  });

  it('navigates to /app/chat when on /app/pipeline (preserves chat history)', () => {
    mockPathname = '/app/pipeline';
    const onNewChat = jest.fn();

    render(<Sidebar sessionId="s1" onNewChat={onNewChat} />);

    const exploreBtn = screen.getByRole('button', { name: /explore/i });
    fireEvent.click(exploreBtn);

    expect(mockPush).toHaveBeenCalledTimes(1);
    expect(mockPush).toHaveBeenCalledWith('/app/chat');
    expect(onNewChat).not.toHaveBeenCalled();
  });

  it('navigates to /app/chat from /app/matches (regression: was wiping chat)', () => {
    mockPathname = '/app/matches';
    const onNewChat = jest.fn();

    render(<Sidebar sessionId="s1" onNewChat={onNewChat} />);

    const exploreBtn = screen.getByRole('button', { name: /explore/i });
    fireEvent.click(exploreBtn);

    expect(mockPush).toHaveBeenCalledWith('/app/chat');
    expect(onNewChat).not.toHaveBeenCalled();
  });
});
