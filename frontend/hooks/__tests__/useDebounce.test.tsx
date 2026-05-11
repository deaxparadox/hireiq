/** @jest-environment jsdom */

// Tests for hooks/useDebounce.ts. Audit F6 added the hook; F7 adds the
// coverage. We use jest fake timers to advance time deterministically
// instead of waiting on real setTimeouts.

import { act, renderHook } from '@testing-library/react';
import { useDebounce } from '../useDebounce';

describe('useDebounce', () => {
  beforeEach(() => {
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it('returns the initial value synchronously', () => {
    const { result } = renderHook(() => useDebounce('hello', 300));
    expect(result.current).toBe('hello');
  });

  it('does not update the debounced value before the delay elapses', () => {
    const { result, rerender } = renderHook(
      ({ value }: { value: string }) => useDebounce(value, 300),
      { initialProps: { value: 'a' } },
    );
    rerender({ value: 'ab' });
    rerender({ value: 'abc' });
    // Still showing the original — 300ms hasn't passed.
    expect(result.current).toBe('a');
  });

  it('updates to the latest value once the delay elapses', () => {
    const { result, rerender } = renderHook(
      ({ value }: { value: string }) => useDebounce(value, 300),
      { initialProps: { value: 'a' } },
    );
    rerender({ value: 'abc' });
    act(() => {
      jest.advanceTimersByTime(300);
    });
    expect(result.current).toBe('abc');
  });

  it('cancels intermediate values when the input keeps changing', () => {
    const { result, rerender } = renderHook(
      ({ value }: { value: string }) => useDebounce(value, 300),
      { initialProps: { value: 'a' } },
    );
    rerender({ value: 'ab' });
    act(() => {
      jest.advanceTimersByTime(150);
    });
    rerender({ value: 'abc' });
    act(() => {
      jest.advanceTimersByTime(150);
    });
    // 300ms total elapsed but the timer reset on the second rerender —
    // only 150ms since the most recent change, so still 'a'.
    expect(result.current).toBe('a');

    act(() => {
      jest.advanceTimersByTime(150);
    });
    // Now 300ms since the last change.
    expect(result.current).toBe('abc');
  });

  it('uses default 300ms when no delay supplied', () => {
    const { result, rerender } = renderHook(
      ({ value }: { value: string }) => useDebounce(value),
      { initialProps: { value: 'a' } },
    );
    rerender({ value: 'b' });
    act(() => {
      jest.advanceTimersByTime(299);
    });
    expect(result.current).toBe('a');
    act(() => {
      jest.advanceTimersByTime(1);
    });
    expect(result.current).toBe('b');
  });

  it('supports a delay of 0 (synchronous-style passthrough next tick)', () => {
    const { result, rerender } = renderHook(
      ({ value }: { value: string }) => useDebounce(value, 0),
      { initialProps: { value: 'a' } },
    );
    rerender({ value: 'b' });
    act(() => {
      jest.advanceTimersByTime(0);
    });
    expect(result.current).toBe('b');
  });

  it('handles non-string values', () => {
    const { result, rerender } = renderHook(
      ({ value }: { value: number }) => useDebounce(value, 100),
      { initialProps: { value: 1 } },
    );
    rerender({ value: 42 });
    act(() => {
      jest.advanceTimersByTime(100);
    });
    expect(result.current).toBe(42);
  });
});
