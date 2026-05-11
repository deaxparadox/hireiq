// frontend/components/portfolio/PortfolioRenderer.tsx

import React, { useEffect, useState, useRef } from 'react';
import {
  FileText,
  RefreshCw,
  Lightbulb,
  BarChart3,
  Zap,
  UserCircle,
  Target,
  DollarSign,
  ClipboardList,
  Star,
  Clock3,
  CheckCircle2,
  Activity,
  Compass,
} from 'lucide-react';
import CareerIntelligenceGrid from './CareerIntelligenceGrid';
import SalaryBenchmarkWidget from './SalaryBenchmarkWidget';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardContent } from '@/components/ui/card';
import { debugError, debugLog } from '../../lib/debugLog';
import { trackEvent, trackInterviewQualitySignal } from '@/lib/analytics';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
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

export interface TransferableStrength {
  skill: string;
  category: string | null;
  weight: number;
  verified: boolean;
}

export interface CriticalGap {
  skill: string;
  weight: number;
  why_it_matters: string;
  suggested_providers: string[];
}

export interface ProofGap {
  skill: string;
  weight: number;
  adjacent_skill: string;
  evidence_hint: string;
}

export interface NextMove {
  timeframe: string;
  action_type: string;
  action: string;
  target_skill: string;
}

export interface CareerIntelligence {
  target_role: string;
  current_role: string | null;
  readiness_pct: number;
  readiness_label: string;
  transition_type: string | null;
  has_assessment: boolean;
  transferable_strengths: TransferableStrength[];
  critical_gaps: CriticalGap[];
  proof_gaps: ProofGap[];
  next_moves: NextMove[];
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
  activity: string;
  job_count_90d: number;
  employer_count: number | null;
  fill_speed: string | null;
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
  resolved_profession_key?: string | null;
}

interface PersonaSummaryResponse {
  persona: PersonaBlock;
  interview_profile: InterviewProfile | null;
  interview_profile_hints?: InterviewProfileHint[] | null;
  skill_plan: SkillPlan | null;
  career_intelligence: CareerIntelligence | null;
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
  no_data:      { dot: "bg-gray-300",   bg: "bg-gray-50",   border: "border-gray-200",  text: "text-gray-500" },
};

const OPPORTUNITY_LABEL_DISPLAY: Record<string, string> = {
  sweet_spot: "Sweet spot",
  high_leverage: "High leverage",
  niche: "Niche specialist",
  hot_crowded: "Hot & crowded",
  competitive: "Competitive",
  tough: "Tough market",
  no_data: "No data",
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
  profileData: Record<string, unknown>;
  sessionId?: string;
  userToken?: string;
  onError?: (error: string) => void;
  manualTrigger?: boolean;
  onCacheClear?: React.MutableRefObject<{ clearCache?: () => void }>;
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
  const generateControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      generateControllerRef.current?.abort();
    };
  }, []);

  const generateProfileHash = (profile: Record<string, unknown>) => {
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
    generateControllerRef.current?.abort();
    const controller = new AbortController();
    generateControllerRef.current = controller;

    try {
      const requestBody = {
        profile_data: profileData,
        session_id: sessionId,
        include_narrative: true,
      };

      const data: PersonaSummaryResponse = await apiClient('/portfolio/generate', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify(requestBody),
      });
      debugLog('Persona summary received:', data);

      setPersonaData(data);
      setLastProfileHash(currentProfileHash);
      saveToCache(data, currentProfileHash);
      trackEvent('portfolio_generated');
    } catch (err: unknown) {
      if (isApiAbortError(err)) return;
      debugError('Persona generation failed:', err);
      const errorMsg = err instanceof ApiError ? err.message : (err instanceof Error ? err.message : 'Failed to generate persona');
      setError(errorMsg);
      if (onError) onError(errorMsg);
    } finally {
      if (generateControllerRef.current === controller) {
        generateControllerRef.current = null;
      }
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

    const currentHash = generateProfileHash(profileData);
    const profileChanged = hasTriggered && personaData && lastProfileHash !== currentHash;

    if (filledFields >= 5 && (!hasTriggered || !personaData || profileChanged)) {
      generatePortfolio(false);
    } else if (filledFields < 5 && personaData) {
      setPersonaData(null);
      setLastProfileHash('');
    }
  }, [JSON.stringify(profileData), hasTriggered, manualTrigger, personaData]);

  // Expose clearCache
  useEffect(() => {
    if (onCacheClear) {
      onCacheClear.current.clearCache = clearCache;
    }
  }, [onCacheClear]);

  // Audit G2: fire `interview_quality_signal` once per loaded persona so we
  // can correlate credibility-score distributions with retention. Guarded
  // against double-fire on re-renders with the same persona payload.
  const lastTrackedPersonaRef = useRef<string | null>(null);
  useEffect(() => {
    if (!personaData) return;
    const score = personaData.persona?.credibility_score;
    if (score === null || score === undefined) return;
    const fingerprint = `${personaData.metadata?.resolved_profession_key ?? ''}:${score}`;
    if (lastTrackedPersonaRef.current === fingerprint) return;
    lastTrackedPersonaRef.current = fingerprint;
    const dimensions = personaData.interview_profile?.strengths?.length ?? 0;
    trackInterviewQualitySignal({
      credibility_score: Math.round(score * 100),
      dimensions_complete: dimensions,
    });
  }, [personaData]);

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

  const IconBadge = ({
    children,
  }: {
    children: React.ReactNode;
    tone?: 'blue' | 'violet' | 'green' | 'amber' | 'slate';
  }) => (
    <span className="inline-flex h-10 w-10 items-center justify-center rounded-full text-primary ">
      <span className="[&>svg]:h-[18px] [&>svg]:w-[18px] [&>svg]:stroke-[2]">{children}</span>
    </span>
  );

  const PersonaSectionRow = ({
    icon,
    title,
    tag,
    subtitle,
    children,
    footer,
  }: {
    icon: React.ReactNode;
    title: string;
    tag?: string;
    subtitle?: string;
    children: React.ReactNode;
    footer?: React.ReactNode;
  }) => (
    <div className="overflow-hidden rounded-md border border-border-light bg-card">
      <div className="grid grid-cols-1 gap-5 p-5 sm:p-6 lg:grid-cols-[260px_minmax(0,1fr)] lg:gap-8">
        <div className="min-w-0">
          <div className="flex items-start gap-3 min-w-0">
            {icon}
            <div className="min-w-0">
              <h3 className="text-[15px] sm:text-[16px] font-semibold tracking-tight text-foreground leading-tight">
                {title}
              </h3>
              {subtitle && (
                <p className="mt-1.5 text-[13px] text-secondary-foreground leading-relaxed">
                  {subtitle}
                </p>
              )}
            </div>
          </div>
        </div>
        <div className="min-w-0">{children}</div>
      </div>
      {footer && (
        <div className="border-t border-border-light bg-muted/20 px-5 py-3.5 sm:px-6">
          {footer}
        </div>
      )}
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
        <Button onClick={handleRetry} className="portfolio-error-retry h-auto">
          Try Again
        </Button>
      </div>
    );
  }

  // ─── NOT ENOUGH DATA STATE ──────────────────────────────────────────

  if (filledFieldCount < 5) {
    return (
      <div className="portfolio-empty">
        <div className="mb-4">
          <IconBadge tone="slate">
            <FileText />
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
            <Zap />
          </IconBadge>
        </div>
        <h2 className="portfolio-empty-title">Generate your career persona</h2>
        <p className="portfolio-empty-text">
          You’ve filled <strong>{filledFieldCount} fields</strong> — ready to create a polished summary.
        </p>
        <Button
          onClick={() => generatePortfolio(false)}
          className="portfolio-generate-btn mt-5 bg-primary hover:bg-primary-hover !text-white px-6 py-3 rounded-xl cursor-pointer text-[15px] font-semibold transition-colors shadow-sm hover:shadow-md active:scale-[0.99] h-auto"
        >
          Generate My Persona
        </Button>
      </div>
    );
  }

  // ─── WAITING STATE ──────────────────────────────────────────────────

  if (!personaData && hasTriggered) {
    return (
      <div className="space-y-4">
        <PersonaSkeleton />
        <div className="text-center">
          <Button
            onClick={handleRetry}
            className="portfolio-error-retry bg-primary hover:bg-primary-hover text-white px-4 py-2 rounded-md cursor-pointer transition-colors h-auto"
          >
            Click here if it&apos;s taking too long
          </Button>
        </div>
      </div>
    );
  }

  if (!personaData) return null;

  // ═══════════════════════════════════════════════════════════════════════
  // SUCCESS STATE — profile-style persona layout
  // ═══════════════════════════════════════════════════════════════════════

  const { persona, interview_profile, career_intelligence, market_view, metadata, transferable_industries } = personaData;

  const resolvedProfessionKey = metadata?.resolved_profession_key ?? null;
  const salaryTargetRole = typeof profileData.target_role === 'string' ? profileData.target_role : '';
  const salaryTargetLocation = typeof profileData.target_location === 'string' ? profileData.target_location : null;
  const rawSalary = profileData.target_salary ?? profileData.min_salary_fulltime;
  const salaryTargetValue =
    typeof rawSalary === 'number'
      ? rawSalary
      : typeof rawSalary === 'string'
        ? parseInt(rawSalary.replace(/[^0-9]/g, ''), 10) || null
        : null;


  const whoPills: { key: string; value: string }[] = [];
  if (persona.experience_level_tag) {
    const levelLabel = EXPERIENCE_TAG_BADGE[persona.experience_level_tag] || persona.experience_level_tag.replace(/_/g, ' ');
    whoPills.push({ key: 'level', value: `Level: ${levelLabel}` });
  }
  const targetLocation = typeof profileData.target_location === 'string' ? profileData.target_location.trim() : '';
  if (targetLocation) whoPills.push({ key: 'location', value: `Location: ${targetLocation}` });
  const targetIndustry = typeof profileData.target_industry === 'string' ? profileData.target_industry.trim() : '';
  if (targetIndustry) whoPills.push({ key: 'industry', value: `Industry: ${targetIndustry}` });

  const strengthList = (career_intelligence?.transferable_strengths ?? [])
    .map(s => s.skill)
    .filter(Boolean)
    .slice(0, 3);
  const developingList = (career_intelligence?.critical_gaps ?? [])
    .map(g => g.skill)
    .filter(Boolean)
    .slice(0, 2);

  const crackedStatus = persona.experience_level_tag === 'director' || persona.experience_level_tag === 'vp' || persona.experience_level_tag === 'c_level'
    ? 'High potential'
    : persona.experience_level_tag === 'senior_ic' || persona.experience_level_tag === 'manager'
      ? 'Strong candidate'
      : persona.experience_level_tag === 'mid_level'
        ? 'Solid foundation'
        : 'Emerging talent';

  const credibilityPct = persona.credibility_score !== null ? Math.round(persona.credibility_score * 100) : null;
  const interviewSignal = persona.ai_verified
    ? credibilityPct !== null && credibilityPct >= 80
      ? `Verified (${credibilityPct}%)`
      : credibilityPct !== null
        ? `In progress (${credibilityPct}%)`
        : 'Verified'
    : 'Not started';

  const availability = (() => {
    const v = profileData.availability_to_start;
    if (v == null) return 'Not specified';
    const s = String(v).trim().toLowerCase();
    if (!s) return 'Not specified';
    if (s === 'immediately' || s === 'immediate') return 'Available immediately';
    return String(v).trim();
  })();

  return (
    <div className="portfolio-container space-y-4 p-5 sm:p-6">
      <PersonaSectionRow
        icon={
          <IconBadge tone="slate">
            <UserCircle />
          </IconBadge>
        }
        title="Who they are"
        tag="who"
        subtitle="The clearest recruiter-facing snapshot of this candidate."
        footer={
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:gap-6">
            <div className="flex items-center gap-2.5">
              <Star className="h-4 w-4 shrink-0 text-emerald-600" strokeWidth={2} />
              <p className="text-[13px] text-foreground">
                <span className="font-semibold">Cracked status:</span>{' '}
                <span className="text-secondary-foreground">{crackedStatus}</span>
              </p>
            </div>
            <div className="flex items-center gap-2.5">
              <Clock3 className="h-4 w-4 shrink-0 text-primary" strokeWidth={2} />
              <p className="text-[13px] text-foreground">
                <span className="font-semibold">Interview signal:</span>{' '}
                <span className="text-secondary-foreground">{interviewSignal}</span>
              </p>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" strokeWidth={2} />
              <p className="text-[13px] text-foreground">
                <span className="font-semibold">Availability:</span>{' '}
                <span className="text-secondary-foreground">{availability}</span>
              </p>
            </div>
          </div>
        }
      >
        <h2 className="text-[20px] sm:text-[22px] font-bold tracking-tight text-foreground leading-snug">
          {persona.headline}
        </h2>

        {whoPills.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {whoPills.map((pill) => (
              <span
                key={pill.key}
                className="inline-flex items-center rounded-md bg-primary/10 px-2.5 py-1 text-[12px] font-medium text-primary"
              >
                {pill.value}
              </span>
            ))}
          </div>
        )}

        <p className="mt-4 text-[14px] text-foreground leading-relaxed whitespace-pre-line">
          {persona.pitch}
        </p>

        {strengthList.length > 0 && (
          <p className="mt-2.5 text-[14px] text-foreground leading-relaxed">
            <span className="font-semibold">Strengths:</span>{' '}
            <span className="text-secondary-foreground">{strengthList.join('; ')}.</span>
          </p>
        )}

        {developingList.length > 0 && (
          <p className="mt-1.5 text-[14px] text-foreground leading-relaxed">
            <span className="font-semibold">Currently developing:</span>{' '}
            <span className="text-secondary-foreground">{developingList.join(', ')}.</span>
          </p>
        )}
      </PersonaSectionRow>

        <PersonaSectionRow
          icon={
            <IconBadge tone="blue">
              <BarChart3 />
            </IconBadge>
          }
          title="What they bring"
          tag="what"
          subtitle={career_intelligence?.transition_type === 'pivot'
            ? `Path from ${career_intelligence.current_role || 'current role'} to ${career_intelligence.target_role}`
            : "Skill gaps, transferable strengths, and what to learn next."}
        >
          {career_intelligence ? (
            <CareerIntelligenceGrid data={career_intelligence} resumeSkills={profileData.resume_skills as string | string[] | null | undefined} />
          ) : (
            <div className="rounded-sm border border-border bg-background p-4 text-[13px] text-secondary-foreground">
              Add a target role to your profile to unlock career intelligence.
            </div>
          )}
        </PersonaSectionRow>

        {/* Audit F10: Where they could fit — surfaces the transferable_industries
            payload the API already returns but that the renderer was ignoring.
            Only renders when at least one of primary/also_fits has entries. */}
        {transferable_industries && (
          (transferable_industries.primary?.length ?? 0) +
            (transferable_industries.also_fits?.length ?? 0) > 0
        ) && (
          <PersonaSectionRow
            icon={
              <IconBadge tone="green">
                <Compass />
              </IconBadge>
            }
            title="Where they could fit"
            tag="fit"
            subtitle="Industries with strong demand for this skill stack — primary fits plus adjacent options worth exploring."
          >
            <div className="space-y-4">
              {transferable_industries.primary && transferable_industries.primary.length > 0 && (
                <div>
                  <h3 className="mb-2 text-[12px] font-semibold uppercase tracking-wide text-muted-foreground">
                    Primary fits
                  </h3>
                  <ul className="space-y-2">
                    {transferable_industries.primary.slice(0, 4).map((fit, idx) => (
                      <li
                        key={`tindp-${idx}-${fit.industry}`}
                        className="rounded-sm border border-border bg-background p-3"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <p className="text-[14px] font-semibold text-foreground">
                              {fit.industry}
                            </p>
                            {fit.reason && (
                              <p className="mt-1 text-[12.5px] leading-relaxed text-secondary-foreground">
                                {fit.reason}
                              </p>
                            )}
                            {fit.example_roles && fit.example_roles.length > 0 && (
                              <p className="mt-1.5 text-[12px] text-muted-foreground">
                                Example roles: {fit.example_roles.slice(0, 3).join(', ')}
                              </p>
                            )}
                          </div>
                          {fit.demand_level && (
                            <span className="inline-flex items-center rounded-md bg-primary/10 px-2 py-0.5 text-[11px] font-medium text-primary whitespace-nowrap">
                              {fit.demand_level} demand
                            </span>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {transferable_industries.also_fits && transferable_industries.also_fits.length > 0 && (
                <div>
                  <h3 className="mb-2 text-[12px] font-semibold uppercase tracking-wide text-muted-foreground">
                    Also fits
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {transferable_industries.also_fits.slice(0, 6).map((fit, idx) => (
                      <span
                        key={`tinda-${idx}-${fit.industry}`}
                        className="inline-flex items-center rounded-md bg-secondary/40 px-2.5 py-1 text-[12px] font-medium text-secondary-foreground"
                        title={fit.reason || undefined}
                      >
                        {fit.industry}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </PersonaSectionRow>
        )}

        {(() => {
          const capitalize = (v: unknown) => {
            const s = String(v).trim();
            return s.charAt(0).toUpperCase() + s.slice(1);
          };
          const motivationEntries = [
            { label: 'Career Priority', value: profileData.career_priority },
            { label: 'Preferred Company Type', value: profileData.target_company_type },
          ].filter(e => e.value != null && String(e.value).trim() !== '');
          if (motivationEntries.length === 0) return null;
          return (
            <PersonaSectionRow
              icon={
                <IconBadge tone="violet">
                  <Zap />
                </IconBadge>
              }
              title="Why they move"
              tag="why"
              subtitle="What's driving this career move and what they're looking for."
            >
              <div className="overflow-hidden rounded-md border border-border-light">
                {motivationEntries.map((entry, i) => (
                  <div
                    key={entry.label}
                    className={`grid grid-cols-[minmax(0,200px)_minmax(0,1fr)] gap-4 px-4 py-3 sm:px-5 ${i > 0 ? 'border-t border-border-light' : ''}`}
                  >
                    <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground self-center">
                      {entry.label.toUpperCase()}
                    </p>
                    <p className="text-[14px] text-foreground self-center">
                      {capitalize(entry.value)}
                    </p>
                  </div>
                ))}
              </div>
            </PersonaSectionRow>
          );
        })()}

        <PersonaSectionRow
          icon={
            <IconBadge tone="blue">
              <Activity />
            </IconBadge>
          }
          title="How they show up"
          tag="signal"
          subtitle="Interview-backed strengths and areas for growth."
        >
          {interview_profile ? (
            <div className="space-y-3">
              {interview_profile.summary && (
                <div className="rounded-sm border border-border bg-background p-4">
                  <p className="text-[13.5px] leading-relaxed text-secondary-foreground">
                    {interview_profile.summary}
                  </p>
                </div>
              )}

              {interview_profile.strengths.length > 0 && (
                <div className="grid gap-3 xl:grid-cols-2">
                  {interview_profile.strengths.slice(0, 2).map((strength, index) => (
                    <div key={index} className="rounded-sm border border-emerald-200 bg-emerald-50/70 p-3.5">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="text-[13.5px] font-semibold text-emerald-900">{strength.label}</p>
                          <p className="mt-1 text-[12.5px] leading-relaxed text-emerald-800/90">{strength.description}</p>
                        </div>
                        <span className="shrink-0 rounded-full bg-emerald-100 px-2 py-1 text-[11px] font-semibold text-emerald-800">
                          {Math.round(strength.score * 100)}%
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {interview_profile.growth_edge && (
                <div className="rounded-sm border border-amber-200 bg-amber-50/70 p-3.5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[13.5px] font-semibold text-amber-900">{interview_profile.growth_edge.label}</p>
                      <p className="mt-1 text-[12.5px] leading-relaxed text-amber-800/90">{interview_profile.growth_edge.diagnosis}</p>
                    </div>
                    <span className="shrink-0 rounded-full bg-amber-100 px-2 py-1 text-[11px] font-semibold text-amber-800">
                      {Math.round(interview_profile.growth_edge.score * 100)}%
                    </span>
                  </div>
                  <div className="mt-3 flex items-start gap-2 rounded-sm bg-amber-100/80 p-2.5">
                    <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden />
                    <p className="text-[12px] leading-relaxed text-amber-900">{interview_profile.growth_edge.tip}</p>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-5">
              <div className="space-y-2">
                <p className="text-[14px] leading-relaxed text-foreground">
                  {persona.ai_verified
                    ? "Your voice session is in progress — one more round to complete your interview signal."
                    : "Complete a voice session to unlock your full interview signal."}
                </p>
                <p className="text-[14px] leading-relaxed text-foreground">
                  The AI voice interview assesses you across 8 dimensions. Once complete, this section will show your top
                  strengths, a growth area with actionable advice, and a recruiter-ready summary.
                </p>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-md border border-border-light bg-card p-4 sm:p-5">
                  <p className="mb-3 text-[14px] font-bold text-foreground">Dimensions assessed</p>
                  <ul className="space-y-1.5">
                    {[
                      'Technical depth',
                      'Domain expertise',
                      'Problem-solving rigor',
                      'Ownership & accountability',
                      'Experience consistency',
                      'Impact evidence',
                      'Communication clarity',
                      'Overall credibility',
                    ].map((dim) => (
                      <li key={dim} className="flex items-start gap-2 text-[13px] leading-relaxed text-foreground">
                        <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-foreground" aria-hidden />
                        {dim}
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-md border border-border-light bg-card p-4 sm:p-5">
                  <p className="mb-3 text-[14px] font-bold text-foreground">Preparation tips</p>
                  <ul className="space-y-3">
                    {(personaData.interview_profile_hints && personaData.interview_profile_hints.length > 0
                      ? personaData.interview_profile_hints.slice(0, 3).map(h => h.tip)
                      : [
                          'Practice explaining 2-3 projects using problem → approach → impact.',
                          'Prepare a 2-minute career story that explains your transitions logically.',
                        ]
                    ).map((tip, index) => (
                      <li key={index} className="flex items-start gap-2 text-[13px] leading-relaxed text-foreground">
                        <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-foreground" aria-hidden />
                        <span>{tip}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </PersonaSectionRow>

        {(() => {
          const humanizeRemote = (v: unknown): string | null => {
            if (v == null) return null;
            const s = String(v).trim().toLowerCase();
            if (!s) return null;
            if (s === 'remote') return 'Remote-first';
            if (s === 'hybrid') return 'Hybrid';
            if (s === 'onsite' || s === 'on-site' || s === 'office') return 'On-site only';
            return String(v).trim();
          };
          const humanizeVisa = (v: unknown): string | null => {
            if (v === true || (typeof v === 'string' && v.trim().toLowerCase() === 'yes')) return 'Visa sponsorship required';
            if (v === false || (typeof v === 'string' && v.trim().toLowerCase() === 'no')) return 'No sponsorship needed';
            if (v != null && String(v).trim() !== '') return String(v).trim();
            return null;
          };
          const humanizeAvailability = (v: unknown): string | null => {
            if (v == null) return null;
            const s = String(v).trim().toLowerCase();
            if (!s) return null;
            if (s === 'immediately' || s === 'immediate') return 'Available immediately';
            return String(v).trim();
          };
          const logisticsEntries = [
            { label: 'Deal Breakers', value: profileData.deal_breakers },
            { label: 'Remote Preference', value: humanizeRemote(profileData.remote_preference) },
            { label: 'Working Languages', value: profileData.working_language_pref },
            { label: 'Visa Sponsorship', value: humanizeVisa(profileData.visa_sponsorship_required) },
            { label: 'Availability', value: humanizeAvailability(profileData.availability_to_start) },
          ].filter(e => e.value != null && String(e.value).trim() !== '');
          if (logisticsEntries.length === 0) return null;
          return (
            <PersonaSectionRow
              icon={
                <IconBadge tone="slate">
                  <ClipboardList />
                </IconBadge>
              }
              title="What to expect"
              tag="objections"
              subtitle="Deal-breakers, preferences, and logistics."
            >
              <div className="space-y-3">
                {logisticsEntries.map((entry) => (
                  <div
                    key={entry.label}
                    className="grid grid-cols-[minmax(0,200px)_minmax(0,1fr)] gap-6"
                  >
                    <p className="text-[12px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                      {entry.label.toUpperCase()}
                    </p>
                    <p className="text-[14px] text-foreground">
                      {String(entry.value)}
                    </p>
                  </div>
                ))}
              </div>
            </PersonaSectionRow>
          );
        })()}

        {salaryTargetRole && (
          <PersonaSectionRow
            icon={
              <IconBadge tone="green">
                <DollarSign />
              </IconBadge>
            }
            title="Salary benchmark"
            subtitle="How your target salary compares to market data for your role."
          >
            <SalaryBenchmarkWidget
              targetRole={salaryTargetRole}
              targetSalary={salaryTargetValue}
              professionKey={resolvedProfessionKey}
            />
          </PersonaSectionRow>
        )}

        {market_view && market_view.industries.length > 0 && (
          <PersonaSectionRow
            icon={
              <IconBadge tone="slate">
                <BarChart3 />
              </IconBadge>
            }
            title="Market outlook"
            subtitle="The industries where your current profile appears most viable."
          >
            <div className="space-y-4">
              {market_view.recommendation && (
                <p className="text-[14px] leading-relaxed text-foreground">
                  {market_view.recommendation}
                </p>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {market_view.industries.map((item, i) => {
                  const style = OPPORTUNITY_STYLE[item.opportunity_label] ?? OPPORTUNITY_STYLE.tough;
                  const label = OPPORTUNITY_LABEL_DISPLAY[item.opportunity_label] ?? item.opportunity_label;
                  const activityLabel =
                    item.activity === "active_hiring" ? "Active hiring" :
                    item.activity === "some_hiring" ? "Some hiring" :
                    item.activity === "limited" ? "Limited" : "No data";
                  const isNoData = item.opportunity_label === 'no_data' || item.activity === 'no_data';
                  return (
                    <div
                      key={`mv-${i}`}
                      className="flex flex-col rounded-md border border-border-light bg-card p-4"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex min-w-0 items-center gap-2">
                          <span className={`h-2 w-2 shrink-0 rounded-full ${style.dot}`} aria-hidden />
                          {onSearchIndustry && !isNoData ? (
                            <Button
                              variant="link"
                              onClick={() => onSearchIndustry(item.industry_name)}
                              className="h-auto cursor-pointer p-0 text-left text-[14px] font-bold text-foreground hover:text-primary hover:underline truncate"
                              title={`Search for companies in ${item.industry_name}`}
                            >
                              {item.industry_name}
                            </Button>
                          ) : (
                            <span className={`truncate text-[14px] font-bold ${isNoData ? 'text-muted-foreground' : 'text-foreground'}`}>
                              {item.industry_name}
                            </span>
                          )}
                        </div>
                        <span className={`shrink-0 rounded-md px-2 py-0.5 text-[11px] font-medium ${style.bg} ${style.text}`}>
                          {label}
                        </span>
                      </div>

                      <p className={`mt-2 flex-1 text-[13px] leading-relaxed ${isNoData ? 'text-muted-foreground' : 'text-secondary-foreground'}`}>
                        {item.market_hint}
                      </p>

                      <div className="mt-3 flex flex-wrap items-center gap-1.5">
                        <span className="inline-flex items-center rounded-md border border-border-light bg-muted/30 px-2 py-0.5 text-[11px] text-secondary-foreground">
                          {activityLabel}
                        </span>
                        {item.employer_count != null && item.employer_count > 0 && (
                          <span className="inline-flex items-center rounded-md border border-border-light bg-muted/30 px-2 py-0.5 text-[11px] text-secondary-foreground">
                            {item.employer_count} employers
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </PersonaSectionRow>
        )}

      <div className="flex justify-center pt-4">
        <Button
          onClick={handleRetry}
          className="gap-2 cursor-pointer rounded-full bg-primary hover:bg-primary-hover text-white px-5"
        >
          <RefreshCw size={16} />
          Regenerate persona
        </Button>
      </div>
    </div>
  );
};

export default PortfolioRenderer;
