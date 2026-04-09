// frontend/components/portfolio/PortfolioRenderer.tsx

import React, { useEffect, useState, useRef } from 'react';
import {
  DocumentTextIcon,
  CheckBadgeIcon,
  SparklesIcon,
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
import { Spinner } from '../ui/ios-spinner';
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
        headers: userToken ? { Authorization: `Bearer ${userToken}` } : {},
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

  // ─── LOADING STATE ──────────────────────────────────────────────────

  if (isLoading) {
    return (
      <div className="portfolio-loading">
        <div className="portfolio-loading-content">
          <Spinner size="xl" className="text-[var(--color-accent)] mx-auto mb-4" />
          <p className="portfolio-loading-text">Generating your persona summary...</p>
          <p className="portfolio-loading-subtext">This takes just a few seconds</p>
        </div>
      </div>
    );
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
        <DocumentTextIcon className="portfolio-empty-icon" />
        <h2 className="portfolio-empty-title">Complete your profile to generate your persona</h2>
        <p className="portfolio-empty-text">
          You have filled <strong>{filledFieldCount} fields</strong>
        </p>
        <p className="portfolio-empty-hint">Fill in at least 5 fields to see your persona</p>
      </div>
    );
  }

  // ─── MANUAL TRIGGER STATE ───────────────────────────────────────────

  if (manualTrigger && !hasTriggered && !personaData) {
    return (
      <div className="portfolio-empty">
        <BoltIcon className="portfolio-empty-icon" />
        <h2 className="portfolio-empty-title">Generate Your Career Persona</h2>
        <p className="portfolio-empty-text">
          You have filled <strong>{filledFieldCount} fields</strong> — ready to create your persona!
        </p>
        <button
          onClick={() => generatePortfolio(false)}
          className="portfolio-generate-btn mt-4 bg-[var(--color-accent)] hover:bg-[var(--color-accent-hover)] !text-white px-6 py-3 rounded-lg cursor-pointer text-base font-medium transition-colors"
        >
          Generate My Persona
        </button>
      </div>
    );
  }

  // ─── WAITING STATE ──────────────────────────────────────────────────

  if (!personaData && hasTriggered) {
    return (
      <div className="portfolio-loading">
        <div className="portfolio-loading-content">
          <Spinner size="xl" className="text-[var(--color-accent)] mx-auto mb-4" />
          <p className="portfolio-loading-text">Preparing your persona...</p>
          <button
            onClick={handleRetry}
            className="portfolio-error-retry mt-4 bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-md cursor-pointer transition-colors"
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
    <div className="portfolio-container space-y-6">

      {/* ─── Block 1: Headline & Pitch ───────────────────────────── */}
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)]">
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <h3 className="section-header-title mb-0">{persona.headline}</h3>
          {persona.experience_level_tag && (
            <span
              className="text-xs font-semibold uppercase tracking-wide px-2.5 py-0.5 rounded-full border bg-[var(--color-surface-elevated)] text-[var(--color-accent)] border-[var(--color-border)]"
              title={persona.experience_level || undefined}
            >
              {EXPERIENCE_TAG_BADGE[persona.experience_level_tag] || persona.experience_level_tag.replace(/_/g, " ")}
            </span>
          )}
        </div>
        {persona.skills_identity && (
          <p className="text-sm italic text-[var(--color-text-secondary)] mb-3 border-l-2 border-[var(--color-accent)] pl-3">
            {persona.skills_identity}
          </p>
        )}
        <p className="text-[var(--color-text-secondary)] text-base leading-relaxed mb-4">{persona.pitch}</p>

        {persona.ai_verified && (
          <p className="text-sm font-semibold text-green-700">
            <CheckBadgeIcon className="w-4 h-4 inline text-green-600 mr-1" />
            Verified via AI Interview
            {persona.credibility_score !== null && (
              <span> — Scored {Math.round(persona.credibility_score * 100)}% on clarity, depth, and impact</span>
            )}
          </p>
        )}
      </div>

      {/* ─── Block 2: Interview Profile ──────────────────────────── */}
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)]">
        <h3 className="section-header-title mb-1 flex items-center gap-2">
          <UserCircleIcon className="w-5 h-5 text-[var(--color-accent)]" />
          Interview Profile
        </h3>

        {interview_profile ? (
          <div className="space-y-4">
            {/* Interview Summary */}
            {interview_profile.summary && (
              <p className="text-sm text-[var(--color-text-secondary)] pb-3 border-b border-[var(--color-border)]">
                {interview_profile.summary}
              </p>
            )}

            {/* Strengths */}
            {interview_profile.strengths.length > 0 && (
              <div>
                <div className="grid gap-3">
                  {interview_profile.strengths.map((s, i) => (
                    <div key={i} className="bg-green-50 border border-green-200 rounded-lg p-3">
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-medium text-green-800">{s.label}</span>
                        <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full">
                          {Math.round(s.score * 100)}%
                        </span>
                      </div>
                      <p className="text-sm text-green-700">{s.description}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Growth Edge */}
            {interview_profile.growth_edge && (
              <div>
                <h4 className="text-sm font-medium text-[var(--color-text-secondary)] uppercase tracking-wide mb-2">
                  Growth Edge
                </h4>
                <div className="bg-amber-50 border border-amber-200 rounded-lg p-3">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-medium text-amber-800">{interview_profile.growth_edge.label}</span>
                    <span className="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full">
                      {Math.round(interview_profile.growth_edge.score * 100)}%
                    </span>
                  </div>
                  <p className="text-sm text-amber-700 mb-2">{interview_profile.growth_edge.diagnosis}</p>
                  <div className="flex items-start gap-2 bg-amber-100 rounded-md p-2">
                    <LightBulbIcon className="w-4 h-4 text-amber-600 mt-0.5 shrink-0" />
                    <p className="text-xs text-amber-800">{interview_profile.growth_edge.tip}</p>
                  </div>
                </div>
              </div>
            )}

          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">
              You haven&apos;t completed an AI interview yet. Complete a voice conversation with Akira
              to get: strengths, one growth edge, and a recruiter-oriented view.
            </p>

            {personaData.interview_profile_hints && personaData.interview_profile_hints.length > 0 && (
              <div>
                <h4 className="text-sm font-medium text-[var(--color-text-secondary)] mb-2">
                  General interview tips{skill_plan?.target_role ? ` for ${skill_plan.target_role}` : ''}:
                </h4>
                <ul className="space-y-1.5 ml-1">
                  {personaData.interview_profile_hints.map((hint, i) => (
                    <li key={i} className="flex items-start gap-2 text-sm text-[var(--color-text-secondary)]">
                      <LightBulbIcon className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                      <span>{hint.tip}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>

      {/* ─── Block 3: Career Intelligence ────────────────────────── */}
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)]">
        <h3 className="section-header-title mb-1 flex items-center gap-2">
          <ArrowTrendingUpIcon className="w-5 h-5 text-[var(--color-accent)]" />
          Career Intelligence
        </h3>

        <div className="space-y-6">

          {/* ── 3a: Skill gaps ──────────────────── */}
          {skill_plan ? (
            <div>
              {skill_plan.hard_skill_gaps.length > 0 ? (
                <div>
                  <p className="text-sm font-medium text-[var(--color-text-secondary)] mb-2">
                    Top skill gaps for you
                  </p>
                  <div className="space-y-2">
                    {visibleGaps.map((gap, i) => (
                      <div key={i} className="flex items-start gap-3 bg-[var(--color-surface-hover,#f5f5f5)] rounded-lg p-3">
                        <div className="shrink-0 w-6 h-6 bg-red-100 text-red-600 rounded-full flex items-center justify-center text-xs font-bold">
                          {i + 1}
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-[var(--color-text)] text-sm">{gap.skill}</p>
                          {gap.why_it_matters && (
                            <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">
                              <span className="font-medium">Why it matters:</span> {gap.why_it_matters}
                            </p>
                          )}
                          <p className="text-xs text-[var(--color-text-muted)] mt-0.5">
                            <span className="font-medium">Reason:</span> {gap.reason}
                          </p>
                          <div className="flex items-center gap-1 mt-1.5">
                            <span className="text-xs text-[var(--color-text-muted)]">Learn more:</span>
                            {gap.suggested_providers.map((p, j) => {
                              const baseUrl = PROVIDER_URLS[p];
                              const url = baseUrl ? `${baseUrl}${encodeURIComponent(gap.skill)}` : null;
                              return url ? (
                                <a
                                  key={j}
                                  href={url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-xs bg-blue-50 text-blue-600 px-2 py-0.5 rounded hover:bg-blue-100 transition-colors"
                                >
                                  {p}
                                </a>
                              ) : (
                                <span key={j} className="text-xs bg-blue-50 text-blue-600 px-2 py-0.5 rounded">
                                  {p}
                                </span>
                              );
                            })}
                          </div>
                        </div>
                      </div>
                    ))}
                    {skill_plan.hard_skill_gaps.length > 3 && !showAllGaps && (
                      <button
                        onClick={() => setShowAllGaps(true)}
                        className="text-xs text-[var(--color-accent)] mt-2 cursor-pointer hover:underline"
                      >
                        Show {skill_plan.hard_skill_gaps.length - 3} more gaps
                      </button>
                    )}
                  </div>
                </div>
              ) : (
                <p className="text-sm text-green-600 bg-green-50 rounded-lg p-3">
                  Great match! No critical skill gaps identified.
                </p>
              )}
            </div>
          ) : (
            <div className="text-sm text-[var(--color-text-secondary)] bg-[var(--color-surface-hover,#f5f5f5)] rounded-lg p-3">
              Add a target role to your profile to see skill gap analysis.
            </div>
          )}

        </div>
      </div>

      {/* ─── Block 4: Market Positioning ───────────────────────────── */}
      {market_view && market_view.industries.length > 0 && (
        <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)]">
          <h3 className="text-lg font-semibold text-[var(--color-text)] mb-4 flex items-center gap-2">
            <ChartBarIcon className="w-5 h-5 text-[var(--color-accent)]" />
            Labor Market Research
          </h3>
          <p className="text-sm text-[var(--color-text-secondary)] mb-4">
            Industries where you have the best odds
          </p>

          <div className="space-y-2">
            {market_view.industries.map((item, i) => {
              const style = OPPORTUNITY_STYLE[item.opportunity_label] ?? OPPORTUNITY_STYLE.tough;
              const label = OPPORTUNITY_LABEL_DISPLAY[item.opportunity_label] ?? item.opportunity_label;
              return (
                <div
                  key={`mv-${i}`}
                  className={`flex items-start gap-3 ${style.bg} border ${style.border} rounded-lg p-3`}
                >
                  {/* Color dot indicator */}
                  <span className={`shrink-0 mt-1.5 w-2.5 h-2.5 rounded-full ${style.dot}`} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      {onSearchIndustry ? (
                        <button
                          onClick={() => onSearchIndustry(item.industry_name)}
                          className={`font-medium text-sm ${style.text} hover:underline cursor-pointer text-left`}
                          title={`Search for companies in ${item.industry_name}`}
                        >
                          {item.industry_name} &rarr;
                        </button>
                      ) : (
                        <span className={`font-medium text-sm ${style.text}`}>
                          {item.industry_name}
                        </span>
                      )}
                      <span className={`text-xs px-1.5 py-0.5 rounded-full ${style.bg} ${style.text} border ${style.border} font-medium`}>
                        {label}
                      </span>
                    </div>
                    <p className={`text-xs ${style.text} opacity-80 mt-0.5`}>
                      {item.market_hint}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Regenerate button */}
      <div className="flex justify-center">
        <button
          onClick={handleRetry}
          className="text-sm text-[var(--color-text-secondary)] hover:text-[var(--color-accent)] transition-colors cursor-pointer"
        >
          Regenerate persona
        </button>
      </div>

    </div>
  );
};

export default PortfolioRenderer;
