'use client';

import type { SWRConfiguration } from 'swr';
import { ApiError, apiClient, type ApiClientOptions, isApiAbortError } from '@/lib/apiClient';

export type ApiSWRKey = string | readonly [string, ApiClientOptions?];

export const apiSWRFetcher = async <T>(key: ApiSWRKey): Promise<T> => {
  if (typeof key === 'string') {
    return apiClient<T>(key);
  }

  const [path, options] = key;
  return apiClient<T>(path, options);
};

export const swrConfig: SWRConfiguration = {
  fetcher: apiSWRFetcher,
  dedupingInterval: 5000,
  revalidateOnFocus: false,
  focusThrottleInterval: 30000,
  errorRetryCount: 2,
  shouldRetryOnError: (error) => {
    if (isApiAbortError(error)) return false;
    if (error instanceof ApiError) {
      return error.status === 429 || error.status >= 500 || error.status === 0;
    }
    return true;
  },
};
