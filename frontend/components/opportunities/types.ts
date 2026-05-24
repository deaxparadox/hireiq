// frontend/components/opportunities/types.ts

import type { Tier } from './tierTheme';

export type OpportunityType = 'company';

// Matching job saved with company (from tiering service)
export interface MatchingJob {
  id: string;
  company_id?: string;
  title: string;
  seniority?: string;
  location?: string;
  location_data?: Array<{ city?: string; country?: string; region?: string }>;
  categories?: string[];
  onet_occupation?: string;
  salary?: string;
  salary_min_usd?: number;
  salary_max_usd?: number;
  description?: string;
  status?: string;
  posted_at?: string;      // When job was originally posted
  last_seen_at?: string;   // When PredictLeads last verified job is open
  first_seen_at?: string;  // Listing freshness (Sprint 2c / composite scoring)
  relevance_reason?: string;  // Why this job matches the user
  source_url?: string;     // LinkedIn/external URL to apply
  onet_code?: string;      // O*NET code (Sprint 3b Story 3 match line)
  // Story 7 (Sprint 2c): extended job fields
  tags?: string[];
  recruiter_name?: string;
  recruiter_title?: string;
  recruiter_contact?: string;
}

export interface BaseOpportunity {
  id?: string;
  name: string;
  type: OpportunityType;
  description?: string;
  website?: string;
  location?: string;
  // Card-specific fields
  whyYouFit?: string;          // Primary value prop (1-2 sentences)
}

export interface Company extends Omit<BaseOpportunity, 'type'> {
  type?: 'company'; // Make optional for backwards compat
  // Story 5: industry is runtime-derived and can be absent.
  industry?: string;
  // Story 7 (Sprint 2c): extended company fields from Supabase schema
  employees_min?: number;
  employees_max?: number;
  logo_url?: string;
  social_url?: string;
  specialties?: string[];
  founded_year?: string;
  company_type?: string;
  funding_stage?: string;
  funding_amount?: string;
  naics6_codes?: string[];
  revenue_range?: string;
  categories?: string[];
  location_data?: Array<{ city?: string; country?: string; region?: string }>;
  match_reasons?: string[];    // Legacy - map to whyYouFit
  positioning_advice?: string[]; // Legacy - map to positioningAdvice
  open_job_count?: number;
  is_hiring?: boolean;
  salary_range?: string;
  source?: 'db' | 'llm' | string;
  relevance_score?: number;
  /** Sprint 3b Story 1: Apply Now (explore = networking / no strong job line-up). */
  match_quality?: 'role_match' | 'skills_match' | 'explore';
  /** Legacy internal eligibility class; may persist on saved companies from older sessions */
  tier?: Tier;
  composite_score?: number; // Story 11: 0-100 numeric score for threshold actions
  /** Sprint 3b Story 4 — browse local match % (may mirror composite_score). */
  match_percentage?: number;
  /** Sprint 3b Story 4 — resume_skills ∩ job tags from browse basic scores. */
  matching_skills?: string[];
  /** Sprint 3b Story 2 — weighted component breakdown (optional on API). */
  score_breakdown?: Record<string, unknown> | null;
  agent_action?: 'auto_draft' | 'recommend' | 'watchlist' | 'ignore';
  tier_reason?: string;  // Human-readable tier reason (e.g., "3 jobs for QA Engineers")
  is_verified?: boolean;
  has_matching_jobs?: boolean;
  matching_job_count?: number;
  matching_jobs?: MatchingJob[];  // Actual matching job objects saved with company
  has_open_jobs?: boolean;  // Has open jobs but none match intent
  tier_c_fallback?: boolean;    // Tier C fallback: no A/B matches, showing nearby companies
  _source_channel?: 'A' | 'B' | 'C';  // Retrieval channel: A=industry, B=LMR, C=KG-adjacent
  origin?: 'chat' | 'matches';
  company_id?: string;
  // Career Intelligence Matching fields (GPT 5.2)
  role_match_job_count?: number;    // Jobs matching user's target ROLE (Tier A)
  skills_match_job_count?: number;  // Jobs using user's SKILLS (Tier B)
  featured_job?: {
    title: string;
    description: string;
    link: string;
    source?: string;
    salary?: string;
    posted_date?: string;
  };
  // ============================================================
  // GRAPH RANKING FIELDS (Week 1: Ontology-Powered Ranking)
  // Added by graph_ranking.py backend service
  // ============================================================
  // graph_score: P→I edge weight (0.0-1.0), e.g., 0.35 means
  //              "35% of Software Developers work in this industry"
  graph_score?: number;
  // graph_why: Human-readable explanation of the score
  //           e.g., "35% of Software Developers work in Information"
  graph_why?: string;

  // ============================================================
  // WEEK 3: Education-Based Graph Explanations (E→P→I paths)
  // Added by enrichment.py when user has education field
  // ============================================================
  // why_this_works: Graph-based explanation showing E→P→I path
  //                 e.g., "35% of Software Developers work in Information,
  //                 and your CS degree aligns with this industry (92% relevance)"
  why_this_works?: string;

  // ============================================================
  // HIRING INTENT SIGNALS (HS-2: Intent Scoring)
  // ============================================================
  intent_grade?: string;       // A-F letter grade
  intent_score?: number;       // 0-100 activity score
  intent_signals?: string[];   // Human-readable signal descriptions

  // Discover/browse fields
  is_trending?: boolean;
  is_new?: boolean;
  salary_summary?: string;
  career_intelligence?: {
    skill_gaps?: string[];
    career_paths?: string[];
    industry_fit?: IndustryFit;
  };
}

/**
 * Industry fit data from ontology.
 *
 * IMPORTANT: employment_share can be null for qualitative edges
 * (education paths, language skills, etc.). UI must handle gracefully.
 */
export interface IndustryFit {
  fit_category: 'primary' | 'secondary' | 'cross_industry' | 'unknown';
  fit_score?: number;           // 0.0 to 1.0, may be null
  employment_share?: number | null;  // Percentage (0.0-1.0), CAN BE NULL
  confidence?: number;
  explanation?: string;
}

/**
 * Format industry fit for display.
 *
 * WORDING: Use "Employment share" or "Industry prevalence", NOT "match %"
 * This is a statistical measure, not a compatibility score.
 *
 * @param fit - IndustryFit object from backend
 * @returns Formatted display string
 */
export function formatIndustryFit(fit: IndustryFit | undefined): string {
  if (!fit) return '';

  const share = fit.employment_share;

  // Handle null/undefined weight gracefully
  if (share === null || share === undefined) {
    // Qualitative fallback - no percentage
    switch (fit.fit_category) {
      case 'primary':
        return 'Commonly associated';
      case 'secondary':
        return 'Growing opportunity';
      case 'cross_industry':
        return 'Cross-industry move';
      default:
        return '';
    }
  }

  // Numeric weight - show as employment share (NOT "match %")
  const pct = Math.round(share * 100);
  return `${pct}% employment share`;
}

export type Opportunity = Company;

// Import InlineJob type for jobs section
import type { InlineJob } from '../dashboard/InlineJobCard';

// Company status type for tracking (flow: interested → contacted → applied → ...)
export type CompanyStatus = 'interested' | 'contacted' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'withdrawn' | 'accepted';

export interface OpportunityCardProps {
  opportunity: Opportunity;
  onSave?: (opportunity: Opportunity) => void;
  isSaved?: boolean;
  onCardClick?: () => void;
  showGraphEnrich?: boolean;  // Server-driven feature flag
  showMatchReasonsProminent?: boolean;  // Show "Why you match" prominently (Matches view) (overrides env var)

  // Kanban-specific features (for saved companies view)
  showJobsSection?: boolean;      // Show expandable jobs section at bottom
  showSavedDate?: boolean;        // Show "Saved X date" + Website row
  savedDate?: string;             // The saved date string (ISO format)
  jobs?: InlineJob[];             // Jobs to display in jobs section
  jobsLoading?: boolean;          // Loading state for jobs fetch
  appliedJobs?: Set<string>;      // Set of job IDs user has applied to
  onFetchJobs?: () => void;       // Callback to fetch jobs for this company
  onToggleJobs?: () => void;      // Callback to toggle jobs expansion
  isJobsExpanded?: boolean;       // Whether jobs section is expanded
  onConnectFirst?: (job: InlineJob) => void;  // Connect First CTA callback
  onApplyTrack?: (job: InlineJob) => void;    // Apply & Track CTA callback
  onConnectAnyway?: () => void;   // Connect Anyway for Tier B/C
  onSaveForAlerts?: () => void;   // Save for Job Alerts for Tier B/C
  onDelete?: () => void;          // Delete/remove callback for kanban
  /** When true, jobs list is hidden (Tier C / jobs disabled); show CTAs inside jobs panel. */
  tierViewJobsDisabled?: boolean;
  /** Explainer under Jobs header when tierViewJobsDisabled */
  jobsTierBlockedMessage?: string;

  // Phase 1 Tracking: Status dropdown and applied date
  companyStatus?: CompanyStatus;  // Current status of saved company
  contactedAt?: string;           // ISO date when marked as contacted
  appliedAt?: string;             // ISO date when marked as applied
  onStatusChange?: (newStatus: CompanyStatus) => void;  // Status change callback
  /** Denser padding/typography for grid tiles (Matches, Shortlist grid). */
  compact?: boolean;
  /** Shortlist: hide value-section headings (see OpportunityValueSection). */
  hideValueHeadings?: boolean;
  /** Highlights the card when selected in a list or detail view. */
  isSelected?: boolean;
}

export interface OpportunityCardHeaderProps {
  opportunity: Opportunity;
  onSave?: (opportunity: Opportunity) => void;
  isSaved?: boolean;
  isSaving?: boolean;
  // Phase 1 Tracking: Status dropdown in header (always visible)
  companyStatus?: CompanyStatus;
  onStatusChange?: (newStatus: CompanyStatus) => void;
  compact?: boolean;
  stackedCompact?: boolean;
}

export interface OpportunityValueSectionProps {
  description?: string;         // Company description (shown first)
  whyYouFit?: string;
  /** Color theme key: Apply Now match_quality or legacy tier letter */
  tier?: Tier | 'role_match' | 'skills_match' | 'explore';
  isExpanded?: boolean;         // Controls visibility of "How to position" section
  // Graph enrich: industry fit explanation (e.g., "35% of Software Developers work in Information")
  industryFitExplanation?: string;
  industryFitShare?: number;
  showGraphEnrich?: boolean;  // Server-driven feature flag
  showMatchReasonsProminent?: boolean;  // Show "Why you match" first and always visible (Matches view)
  // Week 3: Graph-based "Why this works" explanation (E→P→I path)
  whyThisWorks?: string;
  compact?: boolean;
  stackedCompact?: boolean;
  /** Shortlist grid: omit “Why you match” / “Description” headings; body copy only. */
  hideValueHeadings?: boolean;
}

export interface OpportunityDetailsSectionProps {
  opportunity: Opportunity;
  isExpanded: boolean;
  onToggle: () => void;
  showGraphEnrich?: boolean;  // Server-driven feature flag
  compact?: boolean;
  stackedCompact?: boolean;
  isSaved?: boolean;
  onSaveClick?: () => void;
  /** Shortlist + jobs strip: role titles already in “Why you match” / Job matches — skip duplicate Open Roles in insights. */
  hideInsightsOpenRoles?: boolean;
}
