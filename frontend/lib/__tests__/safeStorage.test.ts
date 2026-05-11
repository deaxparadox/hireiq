/** @jest-environment jsdom */

// Audit CR-14: safeStorage should never throw, even when the browser
// blocks writes (Safari private mode → QuotaExceededError, third-party
// cookies disabled → SecurityError).

import { safeGetItem, safeSetItem, safeRemoveItem } from '../safeStorage';

describe('safeStorage (audit CR-14)', () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  it('round-trips a value through localStorage', () => {
    expect(safeSetItem('local', 'k', 'v')).toBe(true);
    expect(safeGetItem('local', 'k')).toBe('v');
    expect(safeRemoveItem('local', 'k')).toBe(true);
    expect(safeGetItem('local', 'k')).toBeNull();
  });

  it('round-trips a value through sessionStorage', () => {
    expect(safeSetItem('session', 'k', 'v')).toBe(true);
    expect(safeGetItem('session', 'k')).toBe('v');
    expect(safeRemoveItem('session', 'k')).toBe(true);
    expect(safeGetItem('session', 'k')).toBeNull();
  });

  it('returns null on read when key is absent (no throw)', () => {
    expect(safeGetItem('local', 'missing')).toBeNull();
  });

  it('returns false on setItem when storage throws (quota / private mode)', () => {
    // jsdom's Storage methods live on Storage.prototype — spy there so
    // the override actually intercepts the call from safeSetItem.
    const spy = jest.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      const err = new Error('QuotaExceededError');
      err.name = 'QuotaExceededError';
      throw err;
    });
    try {
      expect(safeSetItem('local', 'k', 'v')).toBe(false);
    } finally {
      spy.mockRestore();
    }
  });

  it('returns null on getItem when storage throws (no throw)', () => {
    const spy = jest.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('SecurityError');
    });
    try {
      expect(safeGetItem('local', 'k')).toBeNull();
    } finally {
      spy.mockRestore();
    }
  });
});
