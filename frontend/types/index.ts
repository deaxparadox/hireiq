// frontend/types/index.ts
// Centralized type definitions for the frontend application
// This file consolidates types that were previously duplicated across multiple files

// Re-export Company and related types from the canonical source
export type {
  Company,
  Opportunity,
  OpportunityType,
  BaseOpportunity,
  OpportunityCardProps,
  OpportunityCardHeaderProps,
  OpportunityValueSectionProps,
  OpportunityDetailsSectionProps,
} from '../components/opportunities/types';

// Import Company for use in other interfaces
import type { Company } from '../components/opportunities/types';

/**
 * Story 5: canonical company payload shape used in panel/save flows.
 * Matches Sprint 2b runtime schema expectations on frontend.
 */
export interface CompanyData {
  id?: string;
  company_id?: string;
  name: string;
  industry?: string;
  categories?: string[];
  description?: string;
  description_short?: string;
  website?: string;
  location?: string;
  location_data?: Array<{ city?: string; country?: string; region?: string }>;
  open_job_count?: number;
  salary_range?: string;
  ticker?: string;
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
  composite_score?: number;
  match_percentage?: number;
  matching_skills?: string[];
  score_breakdown?: Record<string, unknown> | null;
  agent_action?: 'auto_draft' | 'recommend' | 'watchlist' | 'ignore';
  match_quality?: 'role_match' | 'skills_match' | 'explore';
}

/**
 * Story 5: canonical job payload shape used by inline job displays.
 */
export interface JobData {
  id: string;
  company_id?: string;
  title: string;
  seniority?: string;
  categories?: string[];
  onet_occupation?: string;
  description?: string;
  location?: string;
  location_data?: Array<{ city?: string; country?: string; region?: string }>;
  salary?: string;
  salary_min_usd?: number;
  salary_max_usd?: number;
  source_url?: string;
  posted_at?: string;
  last_seen_at?: string;
  first_seen_at?: string;
  onet_code?: string;
  tags?: string[];
  recruiter_name?: string;
  recruiter_title?: string;
  recruiter_contact?: string;
}

/**
 * Message interface - represents a single chat message
 * Used in useChat.ts and MessageBubble.tsx
 */
export interface Message {
  id: number;
  type: 'user' | 'bot';
  content: string;
  panel_data?: PanelData;
}

/**
 * Server-driven feature flags returned from backend
 */
export interface PanelFeatures {
  show_graph_enrich?: boolean;  // P→I employment share, P→I→P similar roles
}

/**
 * PanelData interface - data structure returned from /chat API
 * Contains company results and display metadata
 */
export interface PanelData {
  action: 'show_companies';
  companies: Company[];
  inline_display_count?: number;
  isNewSearch?: boolean;
  totalShown?: number;
  features?: PanelFeatures;  // Server-driven feature flags
}

/**
 * ProgressEvent interface - SSE progress events from backend
 * Used to show real-time workflow progress to users
 */
export interface ProgressEvent {
  type: 'progress' | 'complete' | 'ping';
  node?: string;
  display_name?: string;
  step_index?: number;
  total_steps?: number;
  timestamp?: string;
}

/**
 * ProfileData interface - user profile data structure (post 012 schema migration).
 * 20 profile fields; optional for progressive completion.
 */
export type ProfileFieldValue = string | number | string[] | Record<string, unknown>[] | undefined;

export interface ProfileData {
  // Career goal
  target_role?: string;
  target_industry?: string;
  target_company_type?: string;
  target_location?: string;

  // Compensation & availability
  min_salary_fulltime?: number | string;
  target_salary?: number | string;
  availability_to_start?: 'immediately' | '2_weeks' | '1_month' | '2_months' | '3_months' | string;
  remote_preference?: 'remote' | 'hybrid' | 'onsite' | 'flexible' | string;
  visa_sponsorship_required?: 'yes' | 'no' | string;
  working_language_pref?: string;
  career_priority?: 'growth' | 'stability' | 'balanced' | string;
  deal_breakers?: string[];
  quantified_achievements?: string[];
  professional_summary?: string;
  confidence_threshold_auto?: number | string;
  confidence_threshold_show?: number | string;
  confidence_threshold_watch?: number | string;

  // Resume
  current_role?: string;
  resume_full_name?: string;
  resume_email?: string;
  resume_file_name?: string;
  raw_cv_filename?: string;
  raw_cv_text?: string;
  resume_education?: Array<{
    id: string;
    school: string;
    degree: string;
    major?: string;
    startYear?: string;
    endYear?: string;
    gpa?: string;
  }>;
  resume_work_experience?: Array<{
    id: string;
    company: string;
    role: string;
    startYear?: string;
    endYear?: string;
    city?: string;
    country?: string;
    description?: string;
  }>;
  resume_skills?: string[];
  other_applications?: Array<{ name?: string; stage?: string }> | string[];
  negotiation_notes?: string;
  urgency_level?: string;
  personal_context?: string;
  rejection_history?: Array<Record<string, unknown>>;

  [key: string]: ProfileFieldValue;
}

/**
 * ChatState interface - full state shape for useChat hook
 */
export interface ChatState {
  messages: Message[];
  isTyping: boolean;
  isLoading: boolean;
  profile: ProfileData;
  sessionId: string | null;
  isReturningUser: boolean;
  progress: ProgressEvent | null;
}
