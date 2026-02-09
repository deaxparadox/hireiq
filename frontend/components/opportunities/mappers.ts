// frontend/components/opportunities/mappers.ts
// Utility functions for mapping between different company data formats

import type { Company, Opportunity } from './types';

/**
 * SavedCompany interface matching the backend response for saved companies.
 * This is the format returned by the /api/companies/saved endpoint.
 */
// Company status type for Phase 1 tracking (flow: interested → contacted → applied → ...)
export type CompanyStatus = 'interested' | 'contacted' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'withdrawn' | 'accepted';

export interface SavedCompany {
  id: string;
  company_id?: string;
  company_data: {
    id?: string;
    name: string;
    industry: string;
    location?: string;
    company_type?: string;
    size?: string;
    description?: string;
    website?: string;
    domain?: string;
    employee_count?: string;
    match_reasons?: string[];
    positioning_advice?: string[];
    relevance_score?: number;
    source?: string;
    // Tier fields (from company_tiering_service)
    tier?: 'A' | 'B' | 'C';
    tier_reason?: string;  // Human-readable tier reason
    is_verified?: boolean;
    has_matching_jobs?: boolean;
    matching_job_count?: number;
    matching_jobs?: any[];  // Actual matching job objects
    has_open_jobs?: boolean;
    origin?: 'chat' | 'matches';
    is_startup?: boolean;
    // Career Intelligence Matching fields (GPT 5.2)
    role_match_job_count?: number;
    skills_match_job_count?: number;
    // Week 3: Education-Based Graph Explanations (E→P→I paths)
    why_this_works?: string;
  };
  chat_id: string;
  search_context: {
    query: string;
    intent: string;
    origin?: 'chat' | 'matches';
    filters?: any;
  };
  status: CompanyStatus;
  previous_status?: CompanyStatus;
  source: 'db' | 'llm';
  saved_at: string;
  status_updated_at: string;
  // Phase 1 Tracking fields
  contacted_at?: string;  // When user reached out to someone at this company
  applied_at?: string;
  application_source?: 'linkedin' | 'company_site' | 'referral' | 'indeed' | 'email' | 'other';
  external_job_url?: string;
  application_notes?: string;
  follow_up_date?: string;
  last_activity_at?: string;
}

/**
 * Maps a SavedCompany object to an Opportunity (Company) object.
 * This allows KanbanCompanyList to use the shared OpportunityCard component.
 *
 * DATA FLOW (2026-01-22):
 * 1. Backend returns saved_companies with company_data JSON
 * 2. This function maps company_data → Company type
 * 3. Company is passed to OpportunityCard → OpportunityCardHeader
 * 4. OpportunityCardHeader extracts tier fields → TierBadge
 * 5. TierBadge displays badge with count ("X role/skill matches")
 *
 * CRITICAL: All tier fields must be mapped for consistent badge display.
 *
 * @param savedCompany - The saved company from the backend
 * @returns An Opportunity object compatible with OpportunityCard
 */
export function mapSavedCompanyToOpportunity(savedCompany: SavedCompany): Company {
  const data = savedCompany.company_data;

  return {
    // Required fields
    id: savedCompany.company_id || data.id || savedCompany.id,
    name: data.name,
    type: 'company',
    industry: data.industry,

    // Optional fields mapped from company_data
    description: data.description,
    website: data.website,
    location: data.location,
    company_type: data.company_type,
    size: data.size,
    employee_count: data.employee_count,
    relevance_score: data.relevance_score,

    // Legacy fields (match_reasons → whyYouFit is handled by OpportunityCard)
    match_reasons: data.match_reasons,
    positioning_advice: data.positioning_advice,

    // Tier fields - critical for consistent badge display
    tier: data.tier,
    tier_reason: data.tier_reason,
    is_verified: data.is_verified,
    has_matching_jobs: data.has_matching_jobs,
    matching_job_count: data.matching_job_count,
    matching_jobs: data.matching_jobs,  // Actual job objects for kanban display
    has_open_jobs: data.has_open_jobs,
    // Career Intelligence Matching fields (GPT 5.2)
    role_match_job_count: data.role_match_job_count,
    skills_match_job_count: data.skills_match_job_count,

    // Week 3: Education-Based Graph Explanations (E→P→I paths)
    why_this_works: data.why_this_works,

    // Source tracking
    source: savedCompany.source,
    origin: data.origin,
    company_id: savedCompany.company_id,
  };
}

/**
 * Batch maps multiple SavedCompany objects to Opportunities.
 *
 * @param savedCompanies - Array of saved companies
 * @returns Array of Opportunity objects
 */
export function mapSavedCompaniesToOpportunities(savedCompanies: SavedCompany[]): Company[] {
  return savedCompanies.map(mapSavedCompanyToOpportunity);
}
