import { useState, useCallback, useEffect } from 'react';
import { useAuth } from './useAuth';
import { useApiQuery } from '@/hooks/useApiQuery';
import { debugError } from '@/lib/debugLog';

type SavedCompanyRef = {
  company_id?: string | number;
  id?: string | number;
  company_name?: string;
  name?: string;
};

const getSavedCompanyIds = (list: SavedCompanyRef[] = []): (string | number)[] =>
  list
    .map((c) => c.company_id || c.id || c.company_name || c.name)
    .filter((id): id is string | number => id != null);

export function useSavedCompanyIds(trigger?: boolean) {
  const { session } = useAuth();
  const [savedCompanyIds, setSavedCompanyIds] = useState<(string | number)[]>([]);
  const shouldFetch = trigger !== false && Boolean(session?.access_token);
  const { data, error, mutate } = useApiQuery<{ data?: SavedCompanyRef[] }>(
    shouldFetch ? '/api/companies/saved' : null,
  );

  useEffect(() => {
    if (!data) return;
    setSavedCompanyIds(getSavedCompanyIds(data.data));
  }, [data]);

  useEffect(() => {
    if (error) {
      debugError('Error fetching saved companies:', error);
    }
  }, [error]);

  const fetchSavedCompanies = useCallback(async () => {
    if (!session?.access_token) return;
    try {
      const next = await mutate();
      setSavedCompanyIds(getSavedCompanyIds(next?.data));
    } catch (error) {
      debugError('Error fetching saved companies:', error);
    }
  }, [mutate, session?.access_token]);

  return { savedCompanyIds, setSavedCompanyIds, refetchSavedCompanies: fetchSavedCompanies };
}
