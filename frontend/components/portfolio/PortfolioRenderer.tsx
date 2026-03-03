// frontend/components/portfolio/PortfolioRenderer.tsx

import React, { useEffect, useState, useRef } from 'react';
import {
  DocumentTextIcon,
  CheckBadgeIcon,
  SparklesIcon,
  AcademicCapIcon,
  ArrowTrendingUpIcon,
  LightBulbIcon,
  BuildingOfficeIcon,
} from '@heroicons/react/24/outline';
import { debugError, debugLog } from '../../lib/debugLog';
import { API_URL } from '@/lib/config';
import '../../styles/Portfolio.css';

// ═══════════════════════════════════════════════════════════════════════════════
// TypeScript interfaces matching PersonaSummaryResponse from backend
// ═══════════════════════════════════════════════════════════════════════════════

interface PersonaBlock {
  headline: string;
  pitch: string;
  ai_verified: boolean;
  credibility_score: number | null;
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

interface InterviewProfile {
  strengths: StrengthItem[];
  growth_edge: GrowthEdge | null;
}

interface SkillGapItem {
  skill: string;
  reason: string;
  suggested_providers: string[];
}

interface SkillPlan {
  target_role: string;
  match_pct: number;
  hard_skill_gaps: SkillGapItem[];
}

interface IndustryFit {
  industry: string;
  reason: string;
  source: string;
}

interface TransferableIndustries {
  primary: IndustryFit[];
  also_fits: IndustryFit[];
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
  skill_plan: SkillPlan | null;
  transferable_industries: TransferableIndustries | null;
  metadata: PersonaMetadata;
}

// Profile fields list (27 total)
const PROFILE_FIELDS = [
  'target_role', 'target_industry', 'target_company_type', 'target_location',
  'min_salary_fulltime', 'min_salary_parttime', 'availability_to_start',
  'preferred_hours_per_week', 'visa_sponsorship_required', 'working_language_pref',
  'purpose_culture_priority', 'diversity_inclusion_priority', 'career_growth_priority',
  'work_life_balance_priority', 'tech_stack_priority', 'location_flexibility_priority',
  'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type',
  'current_role', 'resume_full_name', 'resume_email', 'resume_education',
  'resume_work_experience', 'resume_skills', 'resume_certifications',
];

interface PortfolioRendererProps {
  profileData: Record<string, any>;
  sessionId?: string;
  userToken?: string;
  onError?: (error: string) => void;
  manualTrigger?: boolean;
  onCacheClear?: () => void;
}

const PortfolioRenderer: React.FC<PortfolioRendererProps> = ({
  profileData,
  sessionId,
  userToken,
  onError,
  manualTrigger = true,
  onCacheClear,
}) => {
  const [personaData, setPersonaData] = useState<PersonaSummaryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastProfileHash, setLastProfileHash] = useState<string>('');
  const [hasTriggered, setHasTriggered] = useState(false);

  const generateProfileHash = (profile: Record<string, any>) => {
    const profileString = JSON.stringify(profile, Object.keys(profile).sort());
    return btoa(profileString).slice(0, 16);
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

      const response = await fetch(`${API_URL}/portfolio/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(userToken && { Authorization: `Bearer ${userToken}` }),
        },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        throw new Error(`Server error: ${response.status}`);
      }

      const data: PersonaSummaryResponse = await response.json();
      debugLog('Persona summary received:', data);

      setPersonaData(data);
      setLastProfileHash(currentProfileHash);
      saveToCache(data, currentProfileHash);
    } catch (err: any) {
      debugError('Persona generation failed:', err);
      const errorMsg = err.message || 'Failed to generate persona';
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

    if (filledFields >= 5 && hasTriggered) {
      generatePortfolio(false);
    } else if (filledFields < 5 && personaData) {
      setPersonaData(null);
      setLastProfileHash('');
    }
  }, [JSON.stringify(profileData), hasTriggered]);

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
          <div className="portfolio-loading-spinner"></div>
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
        <h3 className="portfolio-empty-title">Complete your profile to generate your persona</h3>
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
        <SparklesIcon className="portfolio-empty-icon" />
        <h3 className="portfolio-empty-title">Generate Your Career Persona</h3>
        <p className="portfolio-empty-text">
          You have filled <strong>{filledFieldCount} fields</strong> — ready to create your persona!
        </p>
        <button
          onClick={() => generatePortfolio(false)}
          className="portfolio-generate-btn mt-4 bg-[var(--color-accent)] hover:bg-[var(--color-accent-hover)] text-white px-6 py-3 rounded-lg cursor-pointer text-base font-medium transition-colors"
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
          <div className="portfolio-loading-spinner"></div>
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

  const { persona, interview_profile, skill_plan, transferable_industries, metadata } = personaData;

  return (
    <div className="portfolio-container space-y-6">
      {/* ─── Block 1: Pitch + Badge ──────────────────────────────── */}
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)]">
        <h2 className="text-xl font-semibold text-[var(--color-text)] mb-2">{persona.headline}</h2>
        <p className="text-[var(--color-text-secondary)] text-base leading-relaxed mb-4">{persona.pitch}</p>

        {persona.ai_verified && (
          <div className="inline-flex items-center gap-2 bg-green-50 text-green-700 px-3 py-1.5 rounded-full text-sm font-medium">
            <CheckBadgeIcon className="w-4 h-4" />
            <span>AI Verified</span>
            {persona.credibility_score !== null && (
              <span className="bg-green-100 px-2 py-0.5 rounded-full text-xs font-semibold">
                {Math.round(persona.credibility_score * 100)}%
              </span>
            )}
          </div>
        )}
      </div>

      {/* ─── Block 2: Interview Profile ──────────────────────────── */}
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)]">
        <h3 className="text-lg font-semibold text-[var(--color-text)] mb-4 flex items-center gap-2">
          <SparklesIcon className="w-5 h-5 text-[var(--color-accent)]" />
          Interview Profile
        </h3>

        {interview_profile ? (
          <div className="space-y-4">
            {/* Strengths */}
            {interview_profile.strengths.length > 0 && (
              <div>
                <h4 className="text-sm font-medium text-[var(--color-text-secondary)] uppercase tracking-wide mb-2">
                  Your Strengths
                </h4>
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
                    <p className="text-sm text-amber-800">{interview_profile.growth_edge.tip}</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="text-center py-6 text-[var(--color-text-secondary)]">
            <AcademicCapIcon className="w-10 h-10 mx-auto mb-2 opacity-40" />
            <p className="text-sm">
              Complete a voice conversation with Akira to get your interview profile
            </p>
          </div>
        )}
      </div>

      {/* ─── Block 3: Career Intelligence ────────────────────────── */}
      <div className="bg-[var(--color-surface)] rounded-xl p-6 border border-[var(--color-border)]">
        <h3 className="text-lg font-semibold text-[var(--color-text)] mb-4 flex items-center gap-2">
          <ArrowTrendingUpIcon className="w-5 h-5 text-[var(--color-accent)]" />
          Career Intelligence
        </h3>

        <div className="space-y-5">
          {/* Skill Gaps */}
          {skill_plan ? (
            <div>
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-sm font-medium text-[var(--color-text-secondary)] uppercase tracking-wide">
                  Skill Gaps for {skill_plan.target_role}
                </h4>
                <span className="text-xs bg-[var(--color-accent-light,rgba(108,92,231,0.1))] text-[var(--color-accent)] px-2 py-0.5 rounded-full font-medium">
                  {skill_plan.match_pct}% match
                </span>
              </div>
              {skill_plan.hard_skill_gaps.length > 0 ? (
                <div className="space-y-2">
                  {skill_plan.hard_skill_gaps.map((gap, i) => (
                    <div key={i} className="flex items-start gap-3 bg-[var(--color-surface-hover,#f5f5f5)] rounded-lg p-3">
                      <div className="shrink-0 w-6 h-6 bg-red-100 text-red-600 rounded-full flex items-center justify-center text-xs font-bold">
                        {i + 1}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-[var(--color-text)] text-sm">{gap.skill}</p>
                        <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">{gap.reason}</p>
                        <div className="flex gap-1 mt-1.5">
                          {gap.suggested_providers.map((p, j) => (
                            <span key={j} className="text-xs bg-blue-50 text-blue-600 px-2 py-0.5 rounded">
                              {p}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-green-600 bg-green-50 rounded-lg p-3">
                  Great match! No critical skill gaps identified.
                </p>
              )}
            </div>
          ) : (
            <div className="text-sm text-[var(--color-text-secondary)] bg-[var(--color-surface-hover,#f5f5f5)] rounded-lg p-3">
              Add a target role to your profile to see skill gap analysis
            </div>
          )}

          {/* Transferable Industries */}
          {transferable_industries ? (
            <div>
              <h4 className="text-sm font-medium text-[var(--color-text-secondary)] uppercase tracking-wide mb-2">
                Transferable Industries
              </h4>
              <div className="space-y-2">
                {transferable_industries.primary.map((ind, i) => (
                  <div key={`p-${i}`} className="flex items-start gap-3 bg-[var(--color-surface-hover,#f5f5f5)] rounded-lg p-3">
                    <BuildingOfficeIcon className="w-5 h-5 text-[var(--color-accent)] shrink-0 mt-0.5" />
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="font-medium text-[var(--color-text)] text-sm">{ind.industry}</p>
                        <span className="text-xs bg-[var(--color-accent-light,rgba(108,92,231,0.1))] text-[var(--color-accent)] px-1.5 py-0.5 rounded">
                          {ind.source === 'profession' ? 'Role-based' : 'Education-based'}
                        </span>
                      </div>
                      <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">{ind.reason}</p>
                    </div>
                  </div>
                ))}
                {transferable_industries.also_fits.length > 0 && (
                  <>
                    <p className="text-xs text-[var(--color-text-secondary)] uppercase tracking-wide mt-3 mb-1">
                      Also fits
                    </p>
                    {transferable_industries.also_fits.map((ind, i) => (
                      <div key={`a-${i}`} className="flex items-start gap-3 bg-[var(--color-surface-hover,#f5f5f5)] rounded-lg p-3">
                        <BuildingOfficeIcon className="w-5 h-5 text-[var(--color-text-secondary)] shrink-0 mt-0.5" />
                        <div>
                          <div className="flex items-center gap-2">
                            <p className="font-medium text-[var(--color-text)] text-sm">{ind.industry}</p>
                            <span className="text-xs bg-gray-100 text-gray-500 px-1.5 py-0.5 rounded">
                              {ind.source === 'education' ? 'Education' : 'Career path'}
                            </span>
                          </div>
                          <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">{ind.reason}</p>
                        </div>
                      </div>
                    ))}
                  </>
                )}
              </div>
            </div>
          ) : (
            <div className="text-sm text-[var(--color-text-secondary)] bg-[var(--color-surface-hover,#f5f5f5)] rounded-lg p-3">
              Add a target role or education to see industry recommendations
            </div>
          )}
        </div>
      </div>

      {/* Regenerate button */}
      <div className="flex justify-center">
        <button
          onClick={handleRetry}
          className="text-sm text-[var(--color-text-secondary)] hover:text-[var(--color-accent)] transition-colors cursor-pointer"
        >
          Regenerate persona
        </button>
      </div>

      {/* Debug Info */}
      {process.env.NODE_ENV === 'development' && (
        <details className="portfolio-debug">
          <summary className="portfolio-debug-summary">Debug: Persona Data</summary>
          <pre className="portfolio-debug-content">{JSON.stringify(personaData, null, 2)}</pre>
        </details>
      )}
    </div>
  );
};

export default PortfolioRenderer;
