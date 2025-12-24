// frontend/components/opportunities/types.ts

export type OpportunityType = 'company';

export interface BaseOpportunity {
  id?: string;
  name: string;
  type: OpportunityType;
  description?: string;
  website?: string;
  location?: string;
  founded?: number;
  // Card-specific fields
  whyYouFit?: string;          // Primary value prop (1-2 sentences)
  positioningAdvice?: string[]; // 2-3 bullet points
}

export interface Company extends Omit<BaseOpportunity, 'type'> {
  type?: 'company'; // Make optional for backwards compat
  industry: string;
  company_type?: string;
  size?: string;
  employee_count?: string;
  match_reasons?: string[];    // Legacy - map to whyYouFit
  positioning_advice?: string[]; // Legacy - map to positioningAdvice
  active_job_count?: number;
  is_hiring?: boolean;
  funding_stage?: string;
  source?: 'db' | 'llm' | string;
  relevance_score?: number;
  // Tier fields (from company_tiering_service)
  tier?: 'A' | 'B' | 'C';
  is_verified?: boolean;
  has_matching_jobs?: boolean;
  matching_job_count?: number;
  has_open_jobs?: boolean;  // Has open jobs but none match intent
  origin?: 'chat' | 'matches';
  company_id?: string;
  // Work environment & culture fields
  work_env_type?: 'hybrid' | 'remote' | 'onsite' | 'flexible';
  culture_keywords?: string[];
  tech_stack?: string[];
  working_language?: string[];
  visa_sponsorship?: string;  // Renamed from relocation_support
  featured_job?: {
    title: string;
    description: string;
    link: string;
    source?: string;
    salary?: string;
    posted_date?: string;
  };
  // Discover/browse fields
  is_trending?: boolean;
  is_new?: boolean;
  perks?: string[];
  funding_type?: string;
  salary_summary?: string;
  review_scores?: {
    glassdoor?: number;
    blind?: number;
    builtin?: number;
  };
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

export interface OpportunityCardProps {
  opportunity: Opportunity;
  onSave?: (opportunity: Opportunity) => void;
  isSaved?: boolean;
  onCardClick?: () => void;
  showGraphEnrich?: boolean;  // Server-driven feature flag (overrides env var)
}

export interface OpportunityCardHeaderProps {
  opportunity: Opportunity;
  accentColor: 'indigo' | 'emerald';
  onSave?: (opportunity: Opportunity) => void;
  isSaved?: boolean;
  isSaving?: boolean;
  showGraphEnrich?: boolean;  // Server-driven feature flag
}

export interface OpportunityValueSectionProps {
  whyYouFit?: string;
  positioningAdvice?: string[];
  accentColor: 'indigo' | 'emerald';
  // Graph enrich: industry fit explanation (e.g., "35% of Software Developers work in Information")
  industryFitExplanation?: string;
  industryFitShare?: number;
  showGraphEnrich?: boolean;  // Server-driven feature flag
}

export interface OpportunityDetailsSectionProps {
  opportunity: Opportunity;
  isExpanded: boolean;
  onToggle: () => void;
  showGraphEnrich?: boolean;  // Server-driven feature flag
}
