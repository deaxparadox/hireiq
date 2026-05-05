'use client';

import useSWR, { type SWRConfiguration, type SWRResponse } from 'swr';
import type { ApiSWRKey } from '@/lib/swr';

export function useApiQuery<T>(
  key: ApiSWRKey | null,
  config?: SWRConfiguration<T>
): SWRResponse<T> {
  return useSWR<T>(key, config);
}
