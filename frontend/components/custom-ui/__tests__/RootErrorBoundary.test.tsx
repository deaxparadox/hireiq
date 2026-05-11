/** @jest-environment jsdom */

// Audit F1 added the root error boundary. F7 covers it.
// The component is a class component (required for componentDidCatch),
// reports to Sentry, and shows a fallback UI with a reload button.

import { render, screen, fireEvent } from '@testing-library/react';

// Sentry is the only external dep we care about. Spy on it so we can
// assert componentDidCatch captures the exception.
const captureExceptionMock = jest.fn();
jest.mock('@sentry/nextjs', () => ({
  __esModule: true,
  captureException: (...args: unknown[]) => captureExceptionMock(...args),
}));

import { RootErrorBoundary } from '../RootErrorBoundary';

// Silence React's "uncaught error" console noise during these tests —
// we're deliberately throwing inside child components.
const realConsoleError = console.error;

function Boom({ message }: { message: string }): JSX.Element {
  throw new Error(message);
}

describe('RootErrorBoundary', () => {
  beforeAll(() => {
    console.error = jest.fn();
  });
  afterAll(() => {
    console.error = realConsoleError;
  });

  beforeEach(() => {
    captureExceptionMock.mockClear();
  });

  it('renders children when no error is thrown', () => {
    render(
      <RootErrorBoundary>
        <p data-testid="child">hello</p>
      </RootErrorBoundary>,
    );
    expect(screen.getByTestId('child')).toBeInTheDocument();
  });

  it('shows the fallback UI when a child throws', () => {
    render(
      <RootErrorBoundary>
        <Boom message="kaboom" />
      </RootErrorBoundary>,
    );
    expect(screen.getByText(/something went wrong/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /reload page/i })).toBeInTheDocument();
  });

  it('reports the captured exception to Sentry with a boundary=root tag', () => {
    render(
      <RootErrorBoundary>
        <Boom message="kaboom" />
      </RootErrorBoundary>,
    );
    expect(captureExceptionMock).toHaveBeenCalledTimes(1);
    const [errorArg, contextArg] = captureExceptionMock.mock.calls[0] as [
      Error,
      { tags?: Record<string, string>; contexts?: Record<string, unknown> },
    ];
    expect(errorArg).toBeInstanceOf(Error);
    expect(errorArg.message).toBe('kaboom');
    expect(contextArg.tags?.boundary).toBe('root');
    expect(contextArg.contexts?.react).toBeDefined();
  });

  it('renders a clickable Reload button as the recovery action', () => {
    // jsdom's window.location.reload is non-configurable so we can't spy
    // on it cleanly. Verifying the button exists and isn't disabled is
    // enough — the handler itself is a one-liner (window.location.reload()).
    render(
      <RootErrorBoundary>
        <Boom message="kaboom" />
      </RootErrorBoundary>,
    );
    const btn = screen.getByRole('button', { name: /reload page/i });
    expect(btn).toBeInTheDocument();
    expect(btn).not.toBeDisabled();
    // Click should not throw — jsdom's reload is a no-op stub.
    expect(() => fireEvent.click(btn)).not.toThrow();
  });
});
