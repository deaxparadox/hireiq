/**
 * Shared company save/unsave logic.
 *
 * P3.3: Previously this 80+ line block existed in TWO places:
 *   - components/chat/ChatInterface.tsx (chat origin)
 *   - components/settings/DiscoverModal.tsx (matches origin)
 *
 * Both call /api/companies/save and /api/companies/saved/remove with the same
 * data shape. The only differences are:
 *   - origin context (chat vs matches)
 *   - search_context shape (last user message vs "Curated matches")
 *   - chat_id (sessionId vs 'browse')
 *
 * This hook centralises the common logic so:
 *   - the "what fields go into company_data" answer lives in ONE place
 *   - changes to the API contract update both call sites at once
 *   - new contexts (e.g. saving from email outreach screen) just call the hook
 *
 * The "company_data" field list is the canonical contract with the backend
 * /api/companies/save endpoint. If you add a tier/match field to Company,
 * add it here too -- the Saved/Kanban view depends on these being present.
 */

import { useCallback, useEffect, useRef } from 'react';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import { useToast } from '@/components/ui/Toast';
import { trackEvent } from '@/lib/analytics';
import { debugError, debugLog } from '@/lib/debugLog';
import { deriveIndustryDisplay } from '@/components/opportunities/industryTranslator';

// We accept Company-like objects without dragging the full type in here, so
// this hook stays usable from any component that has a "company shape" object
// from the various API endpoints (browse, chat, matches all return slightly
// different keys but share the core fields below).
type CompanyLike = {
  id?: string | number;
  company_id?: string | number;
  name: string;
  industry?: string | string[];
  categories?: string[];
  location?: string;
  location_data?: unknown[];
  description?: string;
  website?: string;
  open_job_count?: number;
  salary_range?: unknown;
  employees_min?: number;
  employees_max?: number;
  founded_year?: string;
  company_type?: string;
  funding_stage?: string;
  funding_amount?: string;
  revenue_range?: string;
  logo_url?: string;
  social_url?: string;
  specialties?: string[];
  match_reasons?: unknown;
  positioning_advice?: string | string[];
  relevance_score?: number;
  match_quality?: string;
  tier?: string;
  tier_reason?: string;
  is_verified?: boolean;
  has_matching_jobs?: boolean;
  matching_job_count?: number;
  matching_jobs?: unknown[];
  has_open_jobs?: boolean;
  role_match_job_count?: number;
  skills_match_job_count?: number;
  source?: string;
  origin?: string;
};

export type SaveOrigin = 'chat' | 'matches' | 'discover' | 'pipeline';

export interface CompanySaveContext {
  /** Source of the save (chat, matches page, etc.). Goes into search_context.origin. */
  origin: SaveOrigin;
  /** Chat session ID, or 'browse' for non-chat origins. */
  chatId: string;
  /** What the user was searching for when they clicked save. */
  searchQuery: string;
  /** Free text describing the user's intent (e.g. 'search_companies', 'browse_companies'). */
  intent: string;
}

export interface UseCompanySaveOptions {
  /** Currently saved company IDs (for optimistic updates). */
  savedCompanyIds: (string | number)[];
  /** Setter for the savedCompanyIds list. */
  setSavedCompanyIds: (updater: (prev: (string | number)[]) => (string | number)[]) => void;
  /** Refresh the full saved-companies list from the server. */
  fetchSavedCompanies: () => Promise<void> | void;
  /** Optional analytics suffix (e.g. {source: 'discover'}). */
  analyticsExtra?: Record<string, unknown>;
}

/**
 * Build the canonical company_data payload for /api/companies/save.
 * Exported so callers that need to construct it manually (e.g. for batch
 * saves) can do so without duplicating field lists.
 */
export function buildSaveData(
  company: CompanyLike,
  context: CompanySaveContext,
): Record<string, unknown> {
  const isLLM = company.source === 'llm' || company.source === 'llm_generated';
  const primaryIndustry = Array.isArray(company.industry)
    ? company.industry.find((value) => typeof value === 'string' && value.trim())
    : company.industry;
  return {
    company_data: {
      name: company.name,
      industry: deriveIndustryDisplay(primaryIndustry, company.categories),
      location: company.location,
      location_data: company.location_data || [],
      categories: company.categories || [],
      description: company.description,
      website: company.website,
      open_job_count: company.open_job_count,
      salary_range: company.salary_range,
      employees_min: company.employees_min,
      employees_max: company.employees_max,
      founded_year: company.founded_year,
      company_type: company.company_type,
      funding_stage: company.funding_stage,
      funding_amount: company.funding_amount,
      revenue_range: company.revenue_range,
      logo_url: company.logo_url,
      social_url: company.social_url,
      specialties: company.specialties,
      match_reasons: company.match_reasons,
      positioning_advice: company.positioning_advice,
      relevance_score: company.relevance_score,
      match_quality: company.match_quality,
      tier:
        company.tier ??
        (company.match_quality === 'role_match'
          ? 'A'
          : company.match_quality === 'skills_match'
            ? 'B'
            : undefined),
      tier_reason: company.tier_reason,
      is_verified: company.is_verified,
      has_matching_jobs: company.has_matching_jobs,
      matching_job_count: company.matching_job_count,
      matching_jobs: company.matching_jobs || [],
      has_open_jobs: company.has_open_jobs,
      role_match_job_count: company.role_match_job_count,
      skills_match_job_count: company.skills_match_job_count,
      source: company.source,
      origin: company.origin || context.origin,
    },
    chat_id: context.chatId,
    search_context: {
      query: context.searchQuery,
      intent: context.intent,
      origin: context.origin,
      filters: {},
    },
    status: 'interested',
    source: isLLM ? 'llm' : 'db',
    company_id: isLLM ? null : (company.company_id || company.id),
  };
}

export function useCompanySave(opts: UseCompanySaveOptions) {
  const toast = useToast();
  const { savedCompanyIds, setSavedCompanyIds, fetchSavedCompanies, analyticsExtra } = opts;
  const activeRequestsRef = useRef<Set<AbortController>>(new Set());

  useEffect(() => {
    return () => {
      activeRequestsRef.current.forEach((controller) => controller.abort());
      activeRequestsRef.current.clear();
    };
  }, []);

  const toggleSaveCompany = useCallback(
    async (company: CompanyLike, context: CompanySaveContext) => {
      const companyId = (company.company_id || company.id || company.name) as string | number;
      const isCurrentlySaved = savedCompanyIds.includes(companyId);
      const controller = new AbortController();
      activeRequestsRef.current.add(controller);

      try {
        if (isCurrentlySaved) {
          // Unsave
          try {
            await apiClient('/api/companies/saved/remove', {
              method: 'DELETE',
              signal: controller.signal,
              body: JSON.stringify({
                company_name: company.name,
                chat_id: context.chatId,
                source: company.source === 'llm' || company.source === 'llm_generated' ? 'llm' : 'db',
                company_id:
                  company.source === 'llm' || company.source === 'llm_generated'
                    ? null
                    : company.id,
              }),
            });
            setSavedCompanyIds((prev) => prev.filter((id) => id !== companyId));
            debugLog('❌ Unsaved company:', company.name);
            toast.info('Company removed', `${company.name} removed from your list`);
          } catch (error) {
            if (isApiAbortError(error)) return;
            // Best-effort local fix when the row was already gone server-side.
            if (error instanceof ApiError && String(error.message).toLowerCase().includes('not found')) {
              setSavedCompanyIds((prev) => prev.filter((id) => id !== companyId));
              toast.info('Company removed', `${company.name} removed from your list`);
            } else {
              debugError('Failed to unsave company:', error);
              await fetchSavedCompanies();
              toast.warning(
                'Manage in Saved',
                `${company.name} needs to be removed from your Saved section directly.`,
              );
            }
          }
          return;
        }

        // Save
        const saveData = buildSaveData(company, context);
        try {
          const result = await apiClient<{ action?: string }>('/api/companies/save', {
            method: 'POST',
            signal: controller.signal,
            body: JSON.stringify(saveData),
          });

          if (result?.action === 'updated') {
            await fetchSavedCompanies();
            toast.info('Already saved', `${company.name} is already in your Saved list.`);
            trackEvent('company_saved', { already_saved: true, ...analyticsExtra });
          } else {
            setSavedCompanyIds((prev) => [...prev, companyId]);
            toast.addToast({
              type: 'success',
              title: 'Company saved',
              message: `${company.name} added to your list`,
              duration: 6000,
              action: {
                label: 'View in Shortlist →',
                onClick: () => { window.location.href = '/app/pipeline'; },
              },
            });
            trackEvent('company_saved', { already_saved: false, ...analyticsExtra });
          }
        } catch (error) {
          if (isApiAbortError(error)) return;
          debugError('Failed to save company:', error);
          const detail = error instanceof ApiError
            ? error.message
            : (error instanceof Error ? error.message : 'Network or server error');
          toast.error('Could not save company', detail);
        }
      } catch (error) {
        if (isApiAbortError(error)) return;
        debugError('Error saving/unsaving company:', error);
        const detail = error instanceof ApiError
          ? error.message
          : (error instanceof Error ? error.message : 'Network or server error');
        toast.error('Could not save company', detail);
      } finally {
        activeRequestsRef.current.delete(controller);
      }
    },
    [savedCompanyIds, setSavedCompanyIds, fetchSavedCompanies, toast, analyticsExtra],
  );

  return { toggleSaveCompany };
}
