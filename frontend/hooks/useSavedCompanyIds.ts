import { useState, useCallback, useEffect } from 'react';
import { useAuth } from './useAuth';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

export function useSavedCompanyIds(trigger?: boolean) {
  const { session } = useAuth();
  const [savedCompanyIds, setSavedCompanyIds] = useState<(string | number)[]>([]);

  const fetchSavedCompanies = useCallback(async () => {
    if (!session?.access_token) return;
    try {
      const data = await apiClient<{ data?: Array<{ company_id?: string | number; id?: string | number; company_name?: string; name?: string }> }>('/api/companies/saved');
      const list = data.data || [];
      const ids = list
        .map((c) => c.company_id || c.id || c.company_name || c.name)
        .filter((id): id is string | number => id != null);
      setSavedCompanyIds(ids);
    } catch (error) {
      debugError('Error fetching saved companies:', error);
    }
  }, [session?.access_token]);

  useEffect(() => {
    if (trigger !== false && session?.access_token) {
      fetchSavedCompanies();
    }
  }, [trigger, session?.access_token, fetchSavedCompanies]);

  return { savedCompanyIds, setSavedCompanyIds, refetchSavedCompanies: fetchSavedCompanies };
}
