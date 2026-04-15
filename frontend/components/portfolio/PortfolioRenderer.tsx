// frontend/components/portfolio/PortfolioRenderer.tsx

import React, { useEffect, useState, useRef } from 'react';
import {
  DocumentTextIcon,
  CheckBadgeIcon,
  SparklesIcon,
  ArrowPathIcon,
  AcademicCapIcon,
  ArrowTrendingUpIcon,
  LightBulbIcon,
  ChartBarIcon,
  BoltIcon,
  UserCircleIcon,
} from '@heroicons/react/24/outline';
import { debugError, debugLog } from '../../lib/debugLog';
import { trackEvent } from '@/lib/analytics';
import { apiClient, ApiError } from '@/lib/apiClient';
import PersonaSkeleton from './PersonaSkeleton';
import '../../styles/Portfolio.css';

// ═══════════════════════════════════════════════════════════════════════════════
// TypeScript interfaces matching PersonaSummaryResponse from backend
// ═══════════════════════════════════════════════════════════════════════════════

interface PersonaBlock {
  headline: string;
  pitch: string;
  /** Sprint 3c Story 4 — one-sentence skills archetype from ontology */
  skills_identity?: string | null;
  experience_level?: string | null;
  experience_level_tag?: string | null;
  ai_verified: boolean;
  credibility_score: number | null;
  ai_verified_description?: string | null;
}

interface StrengthItem {
  label: string;
  description: string;
  dimension: string;
  score: number;
}

interface GrowthEdge {
  label: string;
  diagnosis: string;
  tip: string;
  dimension: string;
  score: number;
}

interface RecruiterView {
  key_strengths: string[];
  concerns: string[];
}

interface InterviewProfile {
  strengths: StrengthItem[];
  growth_edge: GrowthEdge | null;
  summary?: string | null;
  recruiter_view?: RecruiterView | null;
}

interface InterviewProfileHint {
  tip: string;
}

interface SkillGapItem {
  skill: string;
  reason: string;
  why_it_matters: string;
  suggested_providers: string[];
}

interface SkillPlan {
  target_role: string;
  match_pct: number;
  match_label: string;
  hard_skill_gaps: SkillGapItem[];
  external_demand_level?: string | null;
  external_sources?: string[] | null;
}

interface IndustryFit {
  industry: string;
  reason: string;
  source: string;
  demand_hint?: string | null;
  demand_level?: string | null;
  example_roles?: string[] | null;
}

interface TransferableIndustries {
  primary: IndustryFit[];
  also_fits: IndustryFit[];
}

interface MarketViewItem {
  industry_name: string;
  demand_weight: number;
  demand_level: string;
  competition_count: number;
  competition_level: string;
  role_type: string;
  opportunity_label: string;
  market_hint: string;
}

interface MarketView {
  target_role: string;
  industries: MarketViewItem[];
  recommendation: string;
}

interface PersonaMetadata {
  has_assessment: boolean;
  profile_completion: number;
  llm_calls: number;
  generation_time_ms: number;
}

interface PersonaSummaryResponse {
  persona: PersonaBlock;
  interview_profile: InterviewProfile | null;
  interview_profile_hints?: InterviewProfileHint[] | null;
  skill_plan: SkillPlan | null;
  transferable_industries: TransferableIndustries | null;
  market_view?: MarketView | null;
  metadata: PersonaMetadata;
}

// Provider name → search URL prefix for clickable links
const PROVIDER_URLS: Record<string, string> = {
  "Coursera": "https://www.coursera.org/search?query=",
  "Udemy": "https://www.udemy.com/courses/search/?q=",
  "edX": "https://www.edx.org/search?q=",
  "Pluralsight": "https://www.pluralsight.com/search?q=",
  "LinkedIn Learning": "https://www.linkedin.com/learning/search?keywords=",
};

// Opportunity label → visual indicator for market heatmap
const OPPORTUNITY_STYLE: Record<string, { dot: string; bg: string; border: string; text: string }> = {
  sweet_spot:   { dot: "bg-green-500",  bg: "bg-green-50",  border: "border-green-200", text: "text-green-800" },
  high_leverage: { dot: "bg-green-500", bg: "bg-green-50",  border: "border-green-200", text: "text-green-800" },
  niche:        { dot: "bg-blue-500",   bg: "bg-blue-50",   border: "border-blue-200",  text: "text-blue-800" },
  hot_crowded:  { dot: "bg-red-500",    bg: "bg-red-50",    border: "border-red-200",   text: "text-red-800" },
  competitive:  { dot: "bg-amber-500",  bg: "bg-amber-50",  border: "border-amber-200", text: "text-amber-800" },
  tough:        { dot: "bg-gray-400",   bg: "bg-gray-50",   border: "border-gray-200",  text: "text-gray-700" },
};

const OPPORTUNITY_LABEL_DISPLAY: Record<string, string> = {
  sweet_spot: "Sweet spot",
  high_leverage: "High leverage",
  niche: "Niche specialist",
  hot_crowded: "Hot & crowded",
  competitive: "Competitive",
  tough: "Tough market",
};

/** Sprint 3c Story 4 — compact badge copy for experience_level_tag */
const EXPERIENCE_TAG_BADGE: Record<string, string> = {
  early_career: "Early career",
  mid_level: "Mid-level",
  senior_ic: "Senior IC",
  manager: "Manager",
  director: "Director",
  vp: "VP",
  c_level: "C-suite",
};

// Profile fields list (post 012 schema - 20 fields)
const PROFILE_FIELDS = [
  'current_role', 'target_role', 'target_industry', 'target_company_type', 'target_location',
  'min_salary_fulltime', 'target_salary', 'availability_to_start', 'remote_preference',
  'visa_sponsorship_required', 'working_language_pref', 'career_priority',
  'deal_breakers', 'resume_full_name', 'resume_email', 'resume_education',
  'resume_work_experience', 'resume_skills', 'quantified_achievements', 'professional_summary',
];

interface PortfolioRendererProps {
  profileData: Record<string, any>;
  sessionId?: string;
  userToken?: string;
  onError?: (error: string) => void;
  manualTrigger?: boolean;
  onCacheClear?: () => void;
  onSearchIndustry?: (industry: string) => void;
}

const PortfolioRenderer: React.FC<PortfolioRendererProps> = ({
  profileData,
  sessionId,
  userToken,
  onError,
  manualTrigger = true,
  onCacheClear,
  onSearchIndustry,
}) => {
  const [personaData, setPersonaData] = useState<PersonaSummaryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastProfileHash, setLastProfileHash] = useState<string>('');
  const [hasTriggered, setHasTriggered] = useState(false);
  const [showAllGaps, setShowAllGaps] = useState(false);

  const generateProfileHash = (profile: Record<string, any>) => {
    const profileString = JSON.stringify(profile, Object.keys(profile).sort());
    return btoa(encodeURIComponent(profileString)).slice(0, 16);
  };

  const getCacheKey = (sid?: string, token?: string) => {
    const identifier = token ? `user_${token.slice(-8)}` : `session_${sid}`;
    return `persona_cache_${identifier}`;
  };

  const saveToCache = (data: PersonaSummaryResponse, hash: string) => {
    try {
      const cacheData = { persona: data, hash, timestamp: Date.now(), sessionId };
      localStorage.setItem(getCacheKey(sessionId, userToken), JSON.stringify(cacheData));
      debugLog('Persona saved to cache with hash:', hash);
    } catch (err) {
      debugError('Failed to save persona to cache:', err);
    }
  };

  const loadFromCache = (currentHash: string): PersonaSummaryResponse | null => {
    try {
      const cached = localStorage.getItem(getCacheKey(sessionId, userToken));
      if (!cached) return null;
      const cacheData = JSON.parse(cached);
      if (cacheData.hash === currentHash) {
        debugLog('Persona loaded from cache');
        return cacheData.persona;
      }
      localStorage.removeItem(getCacheKey(sessionId, userToken));
      return null;
    } catch (err) {
      debugError('Failed to load persona from cache:', err);
      return null;
    }
  };

  const clearCache = () => {
    try {
      localStorage.removeItem(getCacheKey(sessionId, userToken));
      debugLog('Persona cache cleared');
    } catch (err) {
      debugError('Failed to clear persona cache:', err);
    }
  };

  const generatePortfolio = async (forceRegenerate: boolean = false) => {
    debugLog('generatePortfolio called', { forceRegenerate, manualTrigger, hasTriggered });
    if (isLoading) return;

    const currentProfileHash = generateProfileHash(profileData);

    // Try cache first
    if (!forceRegenerate) {
      const cachedPersona = loadFromCache(currentProfileHash);
      if (cachedPersona) {
        setPersonaData(cachedPersona);
        setLastProfileHash(currentProfileHash);
        setHasTriggered(true);
        return;
      }
    }

    if (!forceRegenerate && personaData && lastProfileHash === currentProfileHash) {
      return;
    }

    setIsLoading(true);
    setError(null);
    setHasTriggered(true);

    try {
      const requestBody = {
        profile_data: profileData,
        session_id: sessionId,
        include_narrative: true,
      };

      const data: PersonaSummaryResponse = await apiClient('/portfolio/generate', {
        method: 'POST',
        body: JSON.stringify(requestBody),
      });
      debugLog('Persona summary received:', data);

      setPersonaData(data);
      setLastProfileHash(currentProfileHash);
      saveToCache(data, currentProfileHash);
      trackEvent('portfolio_generated');
    } catch (err: any) {
      debugError('Persona generation failed:', err);
      const errorMsg = err instanceof ApiError ? err.message : err.message || 'Failed to generate persona';
      setError(errorMsg);
      if (onError) onError(errorMsg);
    } finally {
      setIsLoading(false);
    }
  };

  // Check cache on mount
  useEffect(() => {
    if (!hasTriggered) {
      const currentProfileHash = generateProfileHash(profileData);
      const cachedPersona = loadFromCache(currentProfileHash);
      if (cachedPersona) {
        setPersonaData(cachedPersona);
        setLastProfileHash(currentProfileHash);
        setHasTriggered(true);
      }
    }

    if (manualTrigger) return;

    const filledFields = PROFILE_FIELDS.filter(field => {
      const value = profileData[field];
      return value && value !== '' && (!Array.isArray(value) || value.length > 0);
    }).length;

    if (filledFields >= 5 && (!hasTriggered || !personaData)) {
      generatePortfolio(false);
    } else if (filledFields < 5 && personaData) {
      setPersonaData(null);
      setLastProfileHash('');
    }
  }, [JSON.stringify(profileData), hasTriggered, manualTrigger, personaData]);

  // Expose clearCache
  useEffect(() => {
    if (onCacheClear) {
      (onCacheClear as any).clearCache = clearCache;
    }
  }, [onCacheClear]);

  const handleRetry = () => {
    setPersonaData(null);
    setError(null);
    setLastProfileHash('');
    setShowAllGaps(false);
    generatePortfolio(true);
  };

  const filledFieldCount = PROFILE_FIELDS.filter(field => {
    const value = profileData[field];
    return value && value !== '' && (!Array.isArray(value) || value.length > 0);
  }).length;

  const IconBadge = ({
    children,
    tone = 'blue',
  }: {
    children: React.ReactNode;
    tone?: 'blue' | 'violet' | 'green' | 'amber' | 'slate';
  }) => {
    const toneClasses: Record<NonNullable<typeof tone>, string> = {
      blue: 'bg-blue-50 text-blue-700 ring-blue-100',
      violet: 'bg-violet-50 text-violet-700 ring-violet-100',
      green: 'bg-emerald-50 text-emerald-700 ring-emerald-100',
      amber: 'bg-amber-50 text-amber-700 ring-amber-100',
      slate: 'bg-slate-100 text-slate-700 ring-slate-200',
    };
    return (
      <span className={`inline-flex h-9 w-9 items-center justify-center rounded-xl ring-1 ${toneClasses[tone]}`}>
        <span className="[&>svg]:h-5 [&>svg]:w-5 [&>svg]:stroke-[2]">{children}</span>
      </span>
    );
  };

  const SectionHeader = ({
    icon,
    title,
    subtitle,
  }: {
    icon: React.ReactNode;
    title: string;
    subtitle?: string;
  }) => (
    <div className="flex items-start justify-between gap-4 mb-4">
      <div className="flex items-start gap-3 min-w-0">
        {icon}
        <div className="min-w-0">
          <h3 className="text-[15px] sm:text-[16px] font-semibold tracking-tight text-[var(--color-text-primary)] leading-tight">
            {title}
          </h3>
          {subtitle && (
            <p className="mt-1 text-[12.5px] sm:text-[13px] text-[var(--color-text-secondary)] leading-snug">
              {subtitle}
            </p>
          )}
        </div>
      </div>
    </div>
  );

  // ─── LOADING STATE ──────────────────────────────────────────────────

  if (isLoading) {
    return <PersonaSkeleton />;
  }

  // ─── ERROR STATE ────────────────────────────────────────────────────

  if (error) {
    return (
      <div className="portfolio-error">
        <p className="portfolio-error-text">Error: {error}</p>
        <button onClick={handleRetry} className="portfolio-error-retry">
          Try Again
        </button>
      </div>
    );
  }

  // ─── NOT ENOUGH DATA STATE ──────────────────────────────────────────

  if (filledFieldCount < 5) {
    return (
      <div className="portfolio-empty">
        <div className="mb-4">
          <IconBadge tone="slate">
            <DocumentTextIcon />
          </IconBadge>
        </div>
        <h2 className="portfolio-empty-title">Complete your profile to generate your persona</h2>
        <p className="portfolio-empty-text">
          You’ve filled <strong>{filledFieldCount} fields</strong>.
        </p>
        <p className="portfolio-empty-hint">Add a few more details (at least 5) and we’ll generate a clean, recruiter-ready summary.</p>
      </div>
    );
  }

  // ─── MANUAL TRIGGER STATE ───────────────────────────────────────────

  if (manualTrigger && !hasTriggered && !personaData) {
    return (
      <div className="portfolio-empty">
        <div className="mb-4">
          <IconBadge tone="violet">
            <BoltIcon />
          </IconBadge>
        </div>
        <h2 className="portfolio-empty-title">Generate your career persona</h2>
        <p className="portfolio-empty-text">
          You’ve filled <strong>{filledFieldCount} fields</strong> — ready to create a polished summary.
        </p>
        <button
          onClick={() => generatePortfolio(false)}
          className="portfolio-generate-btn mt-5 bg-[var(--color-accent)] hover:bg-[var(--color-accent-hover)] !text-white px-6 py-3 rounded-xl cursor-pointer text-[15px] font-semibold transition-colors shadow-sm hover:shadow-md active:scale-[0.99]"
        >
          Generate My Persona
        </button>
      </div>
    );
  }

  // ─── WAITING STATE ──────────────────────────────────────────────────

  if (!personaData && hasTriggered) {
    return (
      <div className="space-y-4">
        <PersonaSkeleton />
        <div className="text-center">
          <button
            onClick={handleRetry}
            className="portfolio-error-retry bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-md cursor-pointer transition-colors"
          >
            Click here if it&apos;s taking too long
          </button>
        </div>
      </div>
    );
  }

  if (!personaData) return null;

  // ═══════════════════════════════════════════════════════════════════════
  // SUCCESS STATE — 3-block persona layout
  // ═══════════════════════════════════════════════════════════════════════

  const { persona, interview_profile, skill_plan, transferable_industries, market_view, metadata } = personaData;

  const visibleGaps = skill_plan
    ? (showAllGaps ? skill_plan.hard_skill_gaps : skill_plan.hard_skill_gaps.slice(0, 3))
    : [];

  return (
    <div className="portfolio-container">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left column */}
        <div className="lg:col-span-7 space-y-6">
          <div className="rounded-2xl border border-[var(--color-border)] bg-[linear-gradient(180deg,rgba(37,137,201,0.08),rgba(255,255,255,0))] p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-[18px] sm:text-[20px] font-semibold tracking-tight text-[var(--color-text-primary)] leading-tight">
                    {persona.headline}
                  </h2>
                  {persona.experience_level_tag && (
                    <span
                      className="text-[11px] font-semibold uppercase tracking-wide px-2.5 py-1 rounded-full border bg-white/70 text-[var(--color-accent)] border-[var(--color-border)]"
                      title={persona.experience_level || undefined}
                    >
                      {EXPERIENCE_TAG_BADGE[persona.experience_level_tag] || persona.experience_level_tag.replace(/_/g, ' ')}
                    </span>
                  )}
                </div>
                {persona.skills_identity && (
                  <p className="mt-2 text-[13px] italic text-[var(--color-text-secondary)] border-l-2 border-[var(--color-accent)] pl-3">
                    {persona.skills_identity}
                  </p>
                )}
              </div>

              <div className="flex items-center gap-2 text-[11px] text-[var(--color-text-muted)]">
                <span className="inline-flex items-center gap-1 rounded-full bg-white/70 border border-[var(--color-border)] px-2.5 py-1">
                  <SparklesIcon className="h-4 w-4" />
                  {metadata.generation_time_ms ? `${Math.round(metadata.generation_time_ms / 1000)}s` : 'Generated'}
                </span>
                <span className="inline-flex items-center gap-1 rounded-full bg-white/70 border border-[var(--color-border)] px-2.5 py-1">
                  <DocumentTextIcon className="h-4 w-4" />
                  <span className="font-semibold text-[var(--color-text-secondary)]">{filledFieldCount}</span>/{PROFILE_FIELDS.length}
                </span>
              </div>
            </div>

            <p className="mt-4 text-[14.5px] text-[var(--color-text-secondary)] leading-relaxed">{persona.pitch}</p>

            {persona.ai_verified && (
              <div className="mt-4 inline-flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-[12.5px] font-semibold text-emerald-800">
                <CheckBadgeIcon className="w-5 h-5 text-emerald-600" />
                <span>
                  Verified via AI Interview
                  {persona.credibility_score !== null ? (
                    <span className="font-semibold text-emerald-900"> — {Math.round(persona.credibility_score * 100)}%</span>
                  ) : null}
                </span>
              </div>
            )}
          </div>

          <div className="bg-[var(--color-surface)] rounded-2xl p-6 border border-[var(--color-border)]">
            <SectionHeader
              icon={
                <IconBadge tone="blue">
                  <UserCircleIcon />
                </IconBadge>
              }
              title="Interview profile"
              subtitle="Strengths, one growth edge, and recruiter-oriented notes from your voice interview."
            />

            {interview_profile ? (
              <div className="space-y-4">
                {interview_profile.summary && (
                  <p className="text-[13.5px] text-[var(--color-text-secondary)] pb-3 border-b border-[var(--color-border)] leading-relaxed">
                    {interview_profile.summary}
                  </p>
                )}

                {interview_profile.strengths.length > 0 && (
                  <div className="grid gap-3">
                    {interview_profile.strengths.map((s, i) => (
                      <div key={i} className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <p className="font-semibold text-emerald-900 text-[13.5px]">{s.label}</p>
                            <p className="text-[12.5px] text-emerald-800/90 mt-1 leading-relaxed">{s.description}</p>
                          </div>
                          <span className="shrink-0 text-[11px] bg-emerald-100 text-emerald-800 px-2 py-1 rounded-full font-semibold">
                            {Math.round(s.score * 100)}%
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {interview_profile.growth_edge && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="font-semibold text-amber-900 text-[13.5px]">{interview_profile.growth_edge.label}</p>
                        <p className="text-[12.5px] text-amber-800/90 mt-1 leading-relaxed">{interview_profile.growth_edge.diagnosis}</p>
                      </div>
                      <span className="shrink-0 text-[11px] bg-amber-100 text-amber-800 px-2 py-1 rounded-full font-semibold">
                        {Math.round(interview_profile.growth_edge.score * 100)}%
                      </span>
                    </div>
                    <div className="mt-3 flex items-start gap-2 rounded-lg bg-amber-100/80 p-3">
                      <LightBulbIcon className="w-4 h-4 text-amber-700 mt-0.5 shrink-0" aria-hidden />
                      <p className="text-[12px] text-amber-900 leading-relaxed">{interview_profile.growth_edge.tip}</p>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-4">
                <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-hover,#f5f5f5)] p-4">
                  <p className="text-[13px] text-[var(--color-text-secondary)] leading-relaxed">
                    You haven&apos;t completed an AI interview yet. Do a quick voice chat with Akira to unlock strengths, one growth edge, and recruiter-oriented notes.
                  </p>
                </div>

                {personaData.interview_profile_hints && personaData.interview_profile_hints.length > 0 && (
                  <div>
                    <p className="text-[12px] font-semibold text-[var(--color-text-muted)] uppercase tracking-wide mb-2">
                      Tips{skill_plan?.target_role ? ` for ${skill_plan.target_role}` : ''}:
                    </p>
                    <ul className="space-y-2">
                      {personaData.interview_profile_hints.map((hint, i) => (
                        <li key={i} className="flex items-start gap-2 text-[13px] text-[var(--color-text-secondary)]">
                          <span className="mt-[6px] h-1.5 w-1.5 rounded-full bg-amber-400 shrink-0" aria-hidden />
                          <span className="leading-relaxed">{hint.tip}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Right column */}
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-[var(--color-surface)] rounded-2xl p-6 border border-[var(--color-border)]">
            <SectionHeader
              icon={
                <IconBadge tone="violet">
                  <ArrowTrendingUpIcon />
                </IconBadge>
              }
              title="Career intelligence"
              subtitle="Skill gaps and quick, actionable next steps."
            />

            {skill_plan ? (
              <div>
                {skill_plan.hard_skill_gaps.length > 0 ? (
                  <div className="space-y-3">
                    {visibleGaps.map((gap, i) => (
                      <div
                        key={i}
                        className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-hover,#f7f7f7)] p-4"
                      >
                        <div className="flex items-start gap-3">
                          <div className="shrink-0 h-7 w-7 rounded-lg bg-red-100 text-red-700 flex items-center justify-center text-[12px] font-bold">
                            {i + 1}
                          </div>
                          <div className="min-w-0 flex-1">
                            <p className="font-semibold text-[13.5px] text-[var(--color-text-primary)]">
                              <span className="bg-[var(--color-accent)]/10 text-[var(--color-accent)] px-2 py-0.5 rounded-md">
                                {gap.skill}
                              </span>
                            </p>
                            {gap.why_it_matters && (
                              <p className="text-[12.5px] text-[var(--color-text-secondary)] mt-1 leading-relaxed">
                                <span className="inline-flex items-center rounded-full border border-[var(--color-border)] bg-white px-2 py-0.5 text-[11px] font-semibold text-[var(--color-text-secondary)] mr-2">
                                  Why it matters
                                </span>
                                <span className="font-medium">{gap.why_it_matters}</span>
                              </p>
                            )}
                            <p className="text-[12px] text-[var(--color-text-muted)] mt-1 leading-relaxed">
                              <span className="inline-flex items-center rounded-full border border-[var(--color-border)] bg-white px-2 py-0.5 text-[11px] font-semibold text-[var(--color-text-secondary)] mr-2">
                                Reason
                              </span>
                              {gap.reason}
                            </p>
                            {gap.suggested_providers.length > 0 && (
                              <div className="flex flex-wrap items-center gap-2 mt-3">
                                {gap.suggested_providers.map((p, j) => {
                                  const baseUrl = PROVIDER_URLS[p];
                                  const url = baseUrl ? `${baseUrl}${encodeURIComponent(gap.skill)}` : null;
                                  return url ? (
                                    <a
                                      key={j}
                                      href={url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="text-[12px] bg-white border border-[var(--color-border)] text-[var(--color-text-secondary)] px-2.5 py-1 rounded-full hover:border-[var(--color-accent)] hover:text-[var(--color-accent)] transition-colors"
                                    >
                                      {p}
                                    </a>
                                  ) : (
                                    <span
                                      key={j}
                                      className="text-[12px] bg-white border border-[var(--color-border)] text-[var(--color-text-secondary)] px-2.5 py-1 rounded-full"
                                    >
                                      {p}
                                    </span>
                                  );
                                })}
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}

                    {skill_plan.hard_skill_gaps.length > 3 && !showAllGaps && (
                      <button
                        onClick={() => setShowAllGaps(true)}
                        className="text-[12.5px] font-semibold text-[var(--color-accent)] mt-1 cursor-pointer hover:underline"
                      >
                        Show {skill_plan.hard_skill_gaps.length - 3} more gaps
                      </button>
                    )}
                  </div>
                ) : (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 text-[13px] text-emerald-900">
                    <span className="font-semibold">Great match.</span> No critical skill gaps identified.
                  </div>
                )}
              </div>
            ) : (
              <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-hover,#f7f7f7)] p-4 text-[13px] text-[var(--color-text-secondary)]">
                Add a target role to your profile to see skill gap analysis.
              </div>
            )}
          </div>

        </div>

        {/* Full-width market card to avoid column gaps */}
        {market_view && market_view.industries.length > 0 && (
          <div className="lg:col-span-12 bg-[var(--color-surface)] rounded-2xl p-6 border border-[var(--color-border)]">
            <SectionHeader
              icon={
                <IconBadge tone="amber">
                  <ChartBarIcon />
                </IconBadge>
              }
              title="Labor market research"
              subtitle="Industries where you have the best odds right now."
            />

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {market_view.industries.map((item, i) => {
                const style = OPPORTUNITY_STYLE[item.opportunity_label] ?? OPPORTUNITY_STYLE.tough;
                const label = OPPORTUNITY_LABEL_DISPLAY[item.opportunity_label] ?? item.opportunity_label;
                return (
                  <div
                    key={`mv-${i}`}
                    className="rounded-xl border border-[var(--color-border)] bg-white/70 p-4 hover:bg-white transition-colors"
                  >
                    <div className="flex items-start gap-3">
                      <span className={`shrink-0 mt-1.5 w-2.5 h-2.5 rounded-full ${style.dot}`} />

                      <div className="min-w-0 flex-1">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            {onSearchIndustry ? (
                              <button
                                onClick={() => onSearchIndustry(item.industry_name)}
                                className="font-semibold text-[13.5px] text-[var(--color-text-primary)] hover:underline cursor-pointer text-left"
                                title={`Search for companies in ${item.industry_name}`}
                              >
                                {item.industry_name} &rarr;
                              </button>
                            ) : (
                              <span className="font-semibold text-[13.5px] text-[var(--color-text-primary)]">{item.industry_name}</span>
                            )}
                          </div>

                          <div className="shrink-0 flex items-center justify-end gap-1.5">
                            <span className={`text-[11px] px-2 py-0.5 rounded-full ${style.bg} ${style.text} border ${style.border} font-semibold`}>
                              {label}
                            </span>
                          </div>
                        </div>

                        <p className="text-[12.5px] text-[var(--color-text-secondary)] mt-1 leading-relaxed">
                          {item.market_hint}
                        </p>

                        {(item.demand_level || item.competition_level) && (
                          <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-[var(--color-text-muted)]">
                            {item.demand_level && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-[var(--color-surface-hover,#f7f7f7)] border border-[var(--color-border)] px-2 py-0.5">
                                Demand: <span className="font-semibold text-[var(--color-text-secondary)]">{item.demand_level}</span>
                              </span>
                            )}
                            {item.competition_level && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-[var(--color-surface-hover,#f7f7f7)] border border-[var(--color-border)] px-2 py-0.5">
                                Competition: <span className="font-semibold text-[var(--color-text-secondary)]">{item.competition_level}</span>
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Bottom CTA */}
        <div className="lg:col-span-12 flex justify-center pt-2">
          <button
            onClick={handleRetry}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 text-white px-6 py-3 text-[14px] font-semibold shadow-sm hover:bg-emerald-700 hover:shadow-md active:scale-[0.99] transition-all cursor-pointer"
          >
            <ArrowPathIcon className="h-5 w-5" />
            Regenerate persona
          </button>
        </div>
      </div>
    </div>
  );
};

export default PortfolioRenderer;
