// frontend/components/portfolio/PortfolioRenderer.tsx

import React, { useEffect, useState, useRef } from 'react';
import {
  FileText,
  BadgeCheck,
  RefreshCw,
  Lightbulb,
  BarChart3,
  Zap,
  UserCircle,
  Target,
  DollarSign,
  ClipboardList,
} from 'lucide-react';
import CareerIntelligenceGrid from './CareerIntelligenceGrid';
import SalaryBenchmarkWidget from './SalaryBenchmarkWidget';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardContent } from '@/components/ui/card';
import { debugError, debugLog } from '../../lib/debugLog';
import { trackEvent } from '@/lib/analytics';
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
    tone = 'blue',
  }: {
    children: React.ReactNode;
    tone?: 'blue' | 'violet' | 'green' | 'amber' | 'slate';
  }) => {
    const toneClasses: Record<NonNullable<typeof tone>, string> = {
      blue: 'text-primary',
      violet: 'text-primary',
      green: 'text-primary',
      amber: 'text-primary',
      slate: 'text-primary',
    };
    return (
      <span className={`inline-flex h-9 w-9 items-center justify-center rounded-xl ${toneClasses[tone]}`}>
        <span className="[&>svg]:h-5 [&>svg]:w-5 [&>svg]:stroke-[2]">{children}</span>
      </span>
    );
  };

  const PersonaSectionRow = ({
    icon,
    title,
    tag,
    subtitle,
    children,
  }: {
    icon: React.ReactNode;
    title: string;
    tag?: string;
    subtitle?: string;
    children: React.ReactNode;
  }) => (
    <div className="grid grid-cols-1 gap-5 px-4 py-5 sm:px-5 lg:grid-cols-[360px_minmax(0,1fr)] lg:gap-6">
      <div className="min-w-0">
        <div className="flex items-start gap-3 min-w-0">
          {icon}
          <div className="min-w-0">
            <h3 className="text-[15px] sm:text-[16px] font-semibold tracking-tight text-foreground leading-tight">
              {title}
              {tag && (
                <span className="ml-2 text-[11px] font-normal text-muted-foreground">({tag})</span>
              )}
            </h3>
            {subtitle && (
              <p className="mt-1 text-[12.5px] sm:text-[13px] text-secondary-foreground leading-snug">
                {subtitle}
              </p>
            )}
          </div>
        </div>
      </div>
      <div className="min-w-0">{children}</div>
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

  const { persona, interview_profile, career_intelligence, market_view, metadata } = personaData;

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


  return (
    <div className="portfolio-container rounded-sm p-5 sm:p-6">
      <div className="divide-y divide-border-light rounded-sm border border-border-light bg-card">
        <PersonaSectionRow
          icon={
            <IconBadge tone="slate">
              <UserCircle />
            </IconBadge>
          }
          title="Who they are"
          tag="who"
          subtitle="The clearest recruiter-facing snapshot of this candidate."
        >
          <div className="rounded-sm border border-border bg-background p-4">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-[18px] sm:text-[20px] font-semibold tracking-tight text-foreground leading-tight">
                {persona.headline}
              </h2>
              {persona.experience_level_tag && (
                <span
                  className="text-[11px] font-semibold uppercase tracking-wide px-2.5 py-1 rounded-full border bg-card text-primary border-border"
                  title={persona.experience_level || undefined}
                >
                  {EXPERIENCE_TAG_BADGE[persona.experience_level_tag] || persona.experience_level_tag.replace(/_/g, ' ')}
                </span>
              )}
            </div>

            {(() => {
              const glancePills: { label: string; value: string }[] = [];
              const ye = profileData.years_experience;
              if (ye != null && String(ye).trim() !== '') {
                const n = typeof ye === 'number' ? ye : parseInt(String(ye), 10);
                if (!isNaN(n)) glancePills.push({ label: 'Experience', value: `${n}+ yrs` });
              }
              const tl = profileData.target_location;
              if (tl != null && String(tl).trim() !== '') {
                glancePills.push({ label: 'Location', value: String(tl).trim() });
              }
              const ti = profileData.target_industry;
              if (ti != null && String(ti).trim() !== '') {
                glancePills.push({ label: 'Industry', value: String(ti).trim() });
              }
              if (glancePills.length === 0) return null;
              return (
                <div className="mt-2 flex flex-wrap gap-2">
                  {glancePills.map((pill) => (
                    <span
                      key={pill.label}
                      className="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-wide px-2.5 py-1 rounded-full border bg-card border-border"
                    >
                      <span className="font-normal text-muted-foreground">{pill.label}</span>
                      <span className="font-semibold text-primary">{pill.value}</span>
                    </span>
                  ))}
                </div>
              );
            })()}

            {(() => {
              const raw = profileData.resume_skills;
              if (raw == null) return null;
              const allSkills: string[] = Array.isArray(raw)
                ? raw.map((s: unknown) => String(s).trim()).filter(Boolean)
                : typeof raw === 'string' && raw.trim()
                  ? raw.split(',').map((s: string) => s.trim()).filter(Boolean)
                  : [];
              if (allSkills.length === 0) return null;

              const matchedNames = new Set(
                (career_intelligence?.transferable_strengths ?? []).map(s => s.skill.toLowerCase())
              );
              const matched = allSkills.filter(s => matchedNames.has(s.toLowerCase()));
              const rest = allSkills.filter(s => !matchedNames.has(s.toLowerCase()));
              const skills = [...matched, ...rest];

              const limit = 8;
              const visible = skills.slice(0, limit);
              const remaining = skills.length - limit;
              return (
                <div className="mt-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground mb-1.5">
                    Skills
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {visible.map((s) => (
                      <span
                        key={s}
                        className="inline-flex items-center rounded-full bg-muted px-2.5 py-1 text-[12px] font-medium text-foreground"
                      >
                        {s}
                      </span>
                    ))}
                    {remaining > 0 && (
                      <span className="inline-flex items-center rounded-full bg-muted/50 px-2.5 py-1 text-[12px] text-muted-foreground">
                        +{remaining} more
                      </span>
                    )}
                  </div>
                </div>
              );
            })()}

            {persona.skills_identity && (
              <div className="mt-3 rounded-sm border border-border bg-muted/20 px-3.5 py-2.5">
                <p className="text-[13px] italic text-secondary-foreground">
                  {persona.skills_identity}
                </p>
              </div>
            )}

            <p className="mt-3 text-[14.5px] text-secondary-foreground leading-relaxed whitespace-pre-line">
              {persona.pitch}
            </p>

            {persona.ai_verified && (
              <div className="mt-4 inline-flex items-center gap-2 rounded-sm border border-emerald-200 bg-emerald-50 px-3 py-2 text-[12.5px] font-semibold text-emerald-800">
                <BadgeCheck className="w-4 h-4 text-emerald-600" />
                <span>
                  Interview verified
                  {persona.credibility_score !== null ? (
                    <span className="font-semibold text-emerald-900"> — {Math.round(persona.credibility_score * 100)}%</span>
                  ) : null}
                </span>
              </div>
            )}
          </div>
        </PersonaSectionRow>

        <PersonaSectionRow
          icon={
            <IconBadge tone="blue">
              <Target />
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
              <div className="rounded-sm border border-border bg-background p-4">
                <div className="space-y-3">
                  {motivationEntries.map((entry) => (
                    <div key={entry.label}>
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                        {entry.label}
                      </p>
                      <p className="mt-1 text-[14px] text-foreground">
                        {capitalize(entry.value)}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </PersonaSectionRow>
          );
        })()}

        <PersonaSectionRow
          icon={
            <IconBadge tone={interview_profile ? 'green' : 'amber'}>
              {interview_profile ? <BadgeCheck /> : <Lightbulb />}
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
            <div className="space-y-3">
              <div className="rounded-sm border border-border bg-background p-4">
                <p className="text-[13.5px] font-medium text-foreground">
                  {persona.ai_verified
                    ? "Your voice session is in progress — one more round to complete your interview signal."
                    : "Complete a voice session to unlock your full interview signal."}
                </p>
                <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">
                  The AI voice interview assesses you across 8 dimensions. Once complete, this section will show
                  your top strengths, a growth area with actionable advice, and a recruiter-ready summary.
                </p>
              </div>

              <div className="rounded-sm border border-border bg-muted/30 p-4">
                <p className="mb-2.5 text-[11.5px] font-semibold uppercase tracking-wide text-muted-foreground">Dimensions assessed</p>
                <div className="grid grid-cols-2 gap-x-6 gap-y-1.5">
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
                    <div key={dim} className="flex items-center gap-2 text-[12.5px] text-muted-foreground">
                      <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-border" aria-hidden />
                      {dim}
                    </div>
                  ))}
                </div>
              </div>

              {personaData.interview_profile_hints && personaData.interview_profile_hints.length > 0 && (
                <div className="rounded-sm border border-border bg-background p-4">
                  <p className="mb-2 text-[11.5px] font-semibold uppercase tracking-wide text-muted-foreground">Preparation tips</p>
                  <ul className="space-y-2">
                    {personaData.interview_profile_hints.slice(0, 3).map((hint, index) => (
                      <li key={index} className="flex items-start gap-2 text-[13px] text-secondary-foreground">
                        <span className="mt-[6px] h-1.5 w-1.5 shrink-0 rounded-full bg-amber-400" aria-hidden />
                        <span className="leading-relaxed">{hint.tip}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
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
              <div className="rounded-sm border border-border bg-background p-4">
                <div className="space-y-3">
                  {logisticsEntries.map((entry) => (
                    <div key={entry.label}>
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                        {entry.label}
                      </p>
                      <p className="mt-1 text-[14px] text-foreground">
                        {String(entry.value)}
                      </p>
                    </div>
                  ))}
                </div>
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
            <div className="space-y-3">
              {market_view.recommendation && (
                <div className="rounded-sm border border-border bg-background p-4">
                  <p className="text-[13px] leading-relaxed text-secondary-foreground">
                    {market_view.recommendation}
                  </p>
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-4">
                {market_view.industries.map((item, i) => {
                  const style = OPPORTUNITY_STYLE[item.opportunity_label] ?? OPPORTUNITY_STYLE.tough;
                  const label = OPPORTUNITY_LABEL_DISPLAY[item.opportunity_label] ?? item.opportunity_label;
                  return (
                    <Card
                      key={`mv-${i}`}
                      className="rounded-sm border-border/70 bg-background shadow-none"
                    >
                      <CardContent className="p-3.5">
                        <div className="flex items-start gap-3">
                          <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${style.dot}`} />

                          <div className="min-w-0 flex-1">
                            <div className="flex items-start justify-between gap-3">
                              <div className="min-w-0">
                                {onSearchIndustry ? (
                                  <Button
                                    variant="link"
                                    onClick={() => onSearchIndustry(item.industry_name)}
                                    className="h-auto cursor-pointer p-0 text-left text-[13.5px] font-semibold text-primary hover:text-primary-hover hover:underline"
                                    title={`Search for companies in ${item.industry_name}`}
                                  >
                                    {item.industry_name} &rarr;
                                  </Button>
                                ) : (
                                  <span className="text-[13.5px] pl-0.5 font-semibold text-foreground">{item.industry_name}</span>
                                )}
                              </div>

                              <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${style.bg} ${style.text} ${style.border}`}>
                                {label}
                              </span>
                            </div>

                            <p className="mt-1 text-[12.5px] leading-relaxed text-secondary-foreground">
                              {item.market_hint}
                            </p>

                            <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                              <span className="inline-flex items-center gap-1 rounded-full border border-border bg-surface-hover px-2 py-0.5">
                                <span className="font-semibold text-secondary-foreground">
                                  {item.activity === "active_hiring" ? "Active hiring" :
                                   item.activity === "some_hiring" ? "Some hiring" :
                                   item.activity === "limited" ? "Limited" : "No data"}
                                </span>
                              </span>
                              {item.employer_count != null && item.employer_count > 0 && (
                                <span className="inline-flex items-center gap-1 rounded-full border border-border bg-surface-hover px-2 py-0.5">
                                  <span className="font-semibold text-secondary-foreground">{item.employer_count} employer{item.employer_count !== 1 ? "s" : ""}</span>
                                </span>
                              )}
                            </div>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            </div>
          </PersonaSectionRow>
        )}
      </div>

      <div className="flex justify-center pt-4">
        <Button
          onClick={handleRetry}
          className="gap-2 cursor-pointer bg-primary hover:bg-primary-hover text-white"
        >
          <RefreshCw size={16} />
          Regenerate persona
        </Button>
      </div>
    </div>
  );
};

export default PortfolioRenderer;
