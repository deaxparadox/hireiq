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
  headcount_growth_rate?: string;
  source?: string;
  relevance_score?: number;
  // Work environment & culture fields
  work_env_type?: 'hybrid' | 'remote' | 'onsite' | 'flexible';
  culture_keywords?: string[];
  engineering_culture?: string[];
  tech_stack?: string[];
  working_language?: string[];
  relocation_support?: string;
  career_growth?: string;
  featured_job?: {
    title: string;
    description: string;
    link: string;
    source?: string;
    salary?: string;
    posted_date?: string;
  };
}

export type Opportunity = Company;

export interface OpportunityCardProps {
  opportunity: Opportunity;
  onSave?: (opportunity: Opportunity) => void;
  isSaved?: boolean;
  onCardClick?: () => void;
}

export interface OpportunityCardHeaderProps {
  opportunity: Opportunity;
  accentColor: 'indigo' | 'emerald';
  onSave?: (opportunity: Opportunity) => void;
  isSaved?: boolean;
  isSaving?: boolean;
}

export interface OpportunityValueSectionProps {
  whyYouFit?: string;
  positioningAdvice?: string[];
  accentColor: 'indigo' | 'emerald';
}

export interface OpportunityDetailsSectionProps {
  opportunity: Opportunity;
  isExpanded: boolean;
  onToggle: () => void;
}
