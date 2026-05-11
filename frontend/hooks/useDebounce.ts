// Audit F6: tiny debounce hook for text inputs that trigger API calls or
// expensive memoization. Returns the latest `value` after `delayMs` of
// inactivity. Use with `useMemo` so downstream effects only re-run on the
// settled value, not every keystroke.
//
// Example:
//   const [search, setSearch] = useState('');
//   const debouncedSearch = useDebounce(search, 300);
//   useEffect(() => { fetchResults(debouncedSearch); }, [debouncedSearch]);
//
// Defaults to 300ms — the sweet spot from Nielsen's HCI guidelines (200ms
// feels instantaneous, 1s feels sluggish; 300ms is a comfortable middle).

'use client';

import { useEffect, useState } from 'react';

export function useDebounce<T>(value: T, delayMs: number = 300): T {
  const [debounced, setDebounced] = useState<T>(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);

  return debounced;
}

export default useDebounce;
