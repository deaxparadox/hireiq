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
 * ProfileData interface - user profile data structure
 * Replaces the weak [key: string]: any typing
 *
 * Note: Some fields may be optional as they are progressively filled in
 * during the user's profile completion journey.
 */
export interface ProfileData {
  // Career Goal fields
  target_role?: string;
  target_industry?: string;
  target_company_type?: string;
  target_location?: string;

  // Compensation fields
  min_salary_fulltime?: number | string;
  min_salary_parttime?: number | string;

  // Availability fields
  availability_to_start?: 'immediately' | '2_weeks' | '1_month' | '2_months' | '3_months' | string;
  preferred_hours_per_week?: number | string;

  // Requirements fields
  visa_sponsorship_required?: 'yes' | 'no' | string;
  working_language_pref?: string;

  // Career Priorities (1-5 ratings)
  purpose_culture_priority?: number;
  diversity_inclusion_priority?: number;
  career_growth_priority?: number;
  work_life_balance_priority?: number;
  tech_stack_priority?: number;
  location_flexibility_priority?: number;

  // Soft Skills
  communication_style?: string;
  teamwork_leadership?: string;
  adaptability_creativity?: string;
  personality_type?: string;

  // Resume fields
  current_role?: string;
  resume_full_name?: string;
  resume_email?: string;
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
  resume_certifications?: Array<{ id: string; name: string }>;
  resume_projects?: Array<{
    id: string;
    name: string;
    description?: string;
    technologies?: string;
    url?: string;
  }>;
  resume_languages?: string[];
  resume_achievements?: Array<{
    id: string;
    title: string;
    description?: string;
  }>;
  resume_published_works?: Array<{
    id: string;
    title: string;
    url?: string;
  }>;
  resume_interests?: string[];

  // Allow additional fields for backwards compatibility
  // Updated to support arrays for resume fields
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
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
