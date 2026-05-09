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

  // Persona section row — matches GoalTab/PreferencesTab/ResumeTab styling:
  // 2-column grid with small uppercase header + hint on the left and content
  // on the right, sans-serif throughout. `icon`, `tag`, and `index` are
  // accepted for back-compat with prior call sites but not rendered.
  const PersonaSectionRow = ({
    title,
    subtitle,
    children,
  }: {
    icon?: React.ReactNode;
    title: string;
    tag?: string;
    subtitle?: string;
    children: React.ReactNode;
    index?: number;
  }) => (
    <div className="grid grid-cols-1 gap-5 px-4 py-5 sm:px-5 lg:grid-cols-[360px_minmax(0,1fr)] lg:gap-6">
      <div className="min-w-0">
        <h4 className="text-[12px] font-semibold uppercase tracking-[0.12em] font-card text-foreground">
          {title}
        </h4>
        {subtitle && (
          <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
            {subtitle}
          </p>
        )}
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


  // ─── Hero meta — eyebrow date, glance pills, verification badge. ────
  const todayLabel = new Date()
    .toLocaleDateString('en-US', { month: 'short', day: '2-digit', year: 'numeric' })
    .toUpperCase();

  const heroGlancePills: { label: string; value: string }[] = [];
  {
    const ye = profileData.years_experience;
    if (ye != null && String(ye).trim() !== '') {
      const n = typeof ye === 'number' ? ye : parseInt(String(ye), 10);
      if (!isNaN(n)) heroGlancePills.push({ label: 'Experience', value: `${n}+ yrs` });
    }
    const tl = profileData.target_location;
    if (tl != null && String(tl).trim() !== '') {
      heroGlancePills.push({ label: 'Location', value: String(tl).trim() });
    }
    const ti = profileData.target_industry;
    if (ti != null && String(ti).trim() !== '') {
      heroGlancePills.push({ label: 'Industry', value: String(ti).trim() });
    }
    const tr = profileData.target_role;
    if (tr != null && String(tr).trim() !== '') {
      heroGlancePills.push({ label: 'Target', value: String(tr).trim() });
    }
  }

  return (
    <div className="rounded-sm">
      <div className="divide-y divide-border-light rounded-sm border border-border-light bg-card">
        {/* ─── HERO row ─────────────────────────────────────────────────── */}
        <div className="px-4 py-5 sm:px-5">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-primary font-card text-[18px] font-semibold leading-none text-primary-foreground sm:h-14 sm:w-14 sm:text-[20px]">
              {(typeof profileData.resume_full_name === 'string' && profileData.resume_full_name.trim()
                ? profileData.resume_full_name.trim()
                : 'C').charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              {persona.experience_level_tag && (
                <span
                  className="inline-block font-card text-[11px] font-semibold uppercase tracking-[0.12em] text-primary"
                  title={persona.experience_level || undefined}
                >
                  {EXPERIENCE_TAG_BADGE[persona.experience_level_tag] || persona.experience_level_tag.replace(/_/g, ' ')}
                </span>
              )}
              <h2 className="mt-1 font-card text-[20px] sm:text-[22px] font-semibold leading-snug tracking-tight text-foreground">
                {persona.headline}
              </h2>

              <p className="mt-3 text-[14px] leading-relaxed text-secondary-foreground whitespace-pre-line">
                {persona.pitch}
              </p>

              {persona.ai_verified && (() => {
                const pct = persona.credibility_score !== null ? Math.round(persona.credibility_score * 100) : null;
                return (
                  <div className="mt-5 inline-flex items-stretch gap-0 overflow-hidden rounded-sm border border-emerald-300/60 bg-emerald-50/40">
                    {/* Stamp icon column */}
                    <div className="flex shrink-0 items-center justify-center border-r border-emerald-200/80 bg-emerald-100/40 px-3">
                      <BadgeCheck className="h-5 w-5 text-emerald-600" aria-hidden />
                    </div>
                    {/* Label + score */}
                    <div className="flex flex-col justify-center px-4 py-2">
                      <p className="font-card text-[10px] font-semibold uppercase tracking-[0.18em] leading-none text-emerald-700">
                        Interview verified
                      </p>
                      {pct !== null && (
                        <p className="mt-1.5 flex items-baseline gap-1.5 leading-none">
                          <span className="font-serif text-[22px] font-medium tabular-nums text-emerald-900">
                            {pct}%
                          </span>
                          <span className="font-card text-[10px] uppercase tracking-[0.12em] text-emerald-700">
                            credibility
                          </span>
                        </p>
                      )}
                    </div>
                    {/* Optional progress rail mirroring the percentage */}
                    {pct !== null && (
                      <div className="hidden w-32 self-stretch border-l border-emerald-200/80 bg-white/40 sm:flex sm:flex-col sm:justify-center sm:px-4">
                        <div className="h-[2px] w-full bg-emerald-200/70">
                          <div
                            className="h-full bg-emerald-500"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <p className="mt-2 flex justify-between font-card text-[9px] font-semibold uppercase tracking-[0.14em] text-emerald-700/80">
                          <span>Start</span>
                          <span>Verified</span>
                        </p>
                      </div>
                    )}
                  </div>
                );
              })()}

              {heroGlancePills.length > 0 && (
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {heroGlancePills.map((pill) => (
                    <span
                      key={pill.label}
                      className="inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-2.5 py-1 text-[11px] uppercase tracking-[0.12em] font-card"
                    >
                      <span className="font-semibold text-muted-foreground">{pill.label}</span>
                      <span className="font-semibold text-foreground tracking-normal normal-case">{pill.value}</span>
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* ─── SECTIONS ─────────────────────────────────────────────────── */}
        <PersonaSectionRow
          index={1}
          icon={
            <IconBadge tone="slate">
              <UserCircle />
            </IconBadge>
          }
          title="Skills & identity"
          tag="who"
          subtitle="The capabilities and self-description that anchor this candidate."
        >
          {/* Skills chips (matched first) + the identity blurb. */}
          <div className="rounded-sm border border-border bg-background p-4">
            {persona.skills_identity && (
              <p className="mb-4 text-[13px] italic leading-relaxed text-secondary-foreground">
                {persona.skills_identity}
              </p>
            )}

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

              const limit = 12;
              const matchedVisible = matched.slice(0, limit);
              const restVisible = rest.slice(0, Math.max(0, limit - matchedVisible.length));
              const remaining = allSkills.length - matchedVisible.length - restVisible.length;

              // Donut math — circumference of r=32 ≈ 201, draw arc proportional to matched ratio
              const matchedPct = allSkills.length > 0 ? matched.length / allSkills.length : 0;
              const radius = 32;
              const circumference = 2 * Math.PI * radius;
              const matchedArc = circumference * matchedPct;

              return (
                <div>
                  <div className="mb-5 flex items-center gap-5">
                    <div className="relative shrink-0">
                      <svg viewBox="0 0 80 80" className="h-20 w-20" aria-hidden>
                        <circle
                          cx="40"
                          cy="40"
                          r={radius}
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="6"
                          className="text-border-light"
                        />
                        <circle
                          cx="40"
                          cy="40"
                          r={radius}
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="6"
                          strokeDasharray={`${matchedArc} ${circumference - matchedArc}`}
                          strokeDashoffset={circumference / 4}
                          strokeLinecap="round"
                          className="text-primary"
                          transform="rotate(-90 40 40)"
                        />
                      </svg>
                      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center leading-none">
                        <span className="font-serif text-[18px] font-medium tabular-nums text-foreground">
                          {Math.round(matchedPct * 100)}%
                        </span>
                      </div>
                    </div>
                    <div className="min-w-0">
                      <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
                        Skill match
                      </p>
                      <p className="mt-1 text-[14px] leading-snug text-foreground">
                        <span className="font-semibold tabular-nums">{matched.length}</span>
                        <span className="text-muted-foreground"> / {allSkills.length}</span> skills overlap with the target role
                      </p>
                    </div>
                  </div>

                  <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
                    Core skills
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {matchedVisible.map((s) => (
                      <span
                        key={`m-${s}`}
                        className="inline-flex items-center rounded-full bg-primary px-2.5 py-1 text-[12px] font-medium text-primary-foreground"
                      >
                        {s}
                      </span>
                    ))}
                    {restVisible.map((s) => (
                      <span
                        key={`r-${s}`}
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
          </div>
        </PersonaSectionRow>

        <PersonaSectionRow
          index={2}
          icon={
            <IconBadge tone="blue">
              <Target />
            </IconBadge>
          }
          title="Career trajectory"
          tag="what"
          subtitle={career_intelligence?.transition_type === 'pivot'
            ? `Path from ${career_intelligence.current_role || 'current role'} to ${career_intelligence.target_role}.`
            : "Transferable strengths, skill gaps, and what to learn next."}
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
              index={3}
              icon={
                <IconBadge tone="violet">
                  <Zap />
                </IconBadge>
              }
              title="Motivation"
              tag="why"
              subtitle="What's driving this candidate's next move."
            >
              <dl className="grid grid-cols-1 gap-x-8 gap-y-6 sm:grid-cols-2">
                {motivationEntries.map((entry) => (
                  <div
                    key={entry.label}
                    className="border-l-2 border-primary/40 pl-4"
                  >
                    <dt className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
                      {entry.label}
                    </dt>
                    <dd className="mt-2 text-[16px] font-semibold leading-snug text-foreground">
                      {capitalize(entry.value)}
                    </dd>
                  </div>
                ))}
              </dl>
            </PersonaSectionRow>
          );
        })()}

        <PersonaSectionRow
          index={4}
          icon={
            <IconBadge tone={interview_profile ? 'green' : 'amber'}>
              {interview_profile ? <BadgeCheck /> : <Lightbulb />}
            </IconBadge>
          }
          title="Interview signal"
          tag="signal"
          subtitle="Strengths and growth edges surfaced through the voice interview."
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
                  {interview_profile.strengths.slice(0, 2).map((strength, index) => {
                    const pct = Math.round(strength.score * 100);
                    return (
                      <div key={index} className="rounded-sm border border-emerald-200 bg-emerald-50/70 p-3.5">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <p className="text-[14px] font-semibold leading-snug text-emerald-900">{strength.label}</p>
                            <p className="mt-1 text-[13px] leading-relaxed text-emerald-800/90">{strength.description}</p>
                          </div>
                          <span className="shrink-0 font-serif text-[20px] font-medium leading-none tabular-nums text-emerald-900">
                            {pct}%
                          </span>
                        </div>
                        <div className="mt-3 h-[3px] w-full overflow-hidden rounded-full bg-emerald-200/70">
                          <div
                            className="h-full bg-emerald-500"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {interview_profile.growth_edge && (() => {
                const pct = Math.round(interview_profile.growth_edge.score * 100);
                return (
                  <div className="rounded-sm border border-amber-200 bg-amber-50/70 p-3.5">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[14px] font-semibold leading-snug text-amber-900">{interview_profile.growth_edge.label}</p>
                        <p className="mt-1 text-[13px] leading-relaxed text-amber-800/90">{interview_profile.growth_edge.diagnosis}</p>
                      </div>
                      <span className="shrink-0 font-serif text-[20px] font-medium leading-none tabular-nums text-amber-900">
                        {pct}%
                      </span>
                    </div>
                    <div className="mt-3 h-[3px] w-full overflow-hidden rounded-full bg-amber-200/70">
                      <div
                        className="h-full bg-amber-500"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <div className="mt-3 flex items-start gap-2 rounded-sm bg-amber-100/80 p-2.5">
                      <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden />
                      <p className="text-[12px] leading-relaxed text-amber-900">{interview_profile.growth_edge.tip}</p>
                    </div>
                  </div>
                );
              })()}
            </div>
          ) : (
            <div className="space-y-6">
              <p className="border-l-2 border-primary/40 pl-4 text-[15px] font-medium leading-relaxed text-foreground">
                {persona.ai_verified
                  ? "Your voice session is in progress — one more round to complete your interview signal."
                  : "Complete a voice session to unlock your full interview signal."}
                <span className="mt-2 block text-[13px] font-normal leading-relaxed text-muted-foreground">
                  The AI voice interview assesses you across 8 dimensions. Once complete, this section will show
                  your top strengths, a growth area with actionable advice, and a recruiter-ready summary.
                </span>
              </p>

              <div>
                <div className="flex items-baseline justify-between gap-3">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
                    Dimensions assessed
                  </p>
                  <p className="text-[11px] font-card text-muted-foreground">8 dimensions</p>
                </div>
                <div className="mt-3 h-px w-full bg-border-light" />
                <ol className="mt-6 grid grid-cols-1 gap-x-10 gap-y-5 sm:grid-cols-2">
                  {[
                    'Technical depth',
                    'Domain expertise',
                    'Problem-solving rigor',
                    'Ownership & accountability',
                    'Experience consistency',
                    'Impact evidence',
                    'Communication clarity',
                    'Overall credibility',
                  ].map((dim, idx) => (
                    <li
                      key={dim}
                      className="grid grid-cols-[36px_minmax(0,1fr)] gap-x-4 sm:grid-cols-[44px_minmax(0,1fr)] sm:gap-x-5"
                    >
                      <span
                        className="font-serif text-[24px] sm:text-[28px] font-medium leading-none tabular-nums text-foreground/25 select-none"
                        aria-hidden
                      >
                        {String(idx + 1).padStart(2, '0')}
                      </span>
                      <span className="self-center text-[14px] font-medium leading-snug text-foreground">
                        {dim}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>

              {personaData.interview_profile_hints && personaData.interview_profile_hints.length > 0 && (
                <div>
                  <div className="flex items-baseline justify-between gap-3">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
                      Preparation tips
                    </p>
                    <p className="text-[11px] font-card text-muted-foreground">
                      {personaData.interview_profile_hints.slice(0, 3).length} {personaData.interview_profile_hints.slice(0, 3).length === 1 ? 'tip' : 'tips'}
                    </p>
                  </div>
                  <div className="mt-3 h-px w-full bg-border-light" />
                  <ol className="mt-6 space-y-5">
                    {personaData.interview_profile_hints.slice(0, 3).map((hint, index) => (
                      <li
                        key={index}
                        className="grid grid-cols-[44px_minmax(0,1fr)] gap-x-5 sm:grid-cols-[56px_minmax(0,1fr)] sm:gap-x-7"
                      >
                        <span
                          className="font-serif text-[28px] sm:text-[34px] font-medium leading-none tabular-nums text-foreground/25 select-none"
                          aria-hidden
                        >
                          {String(index + 1).padStart(2, '0')}
                        </span>
                        <p className="self-center text-[14px] leading-relaxed text-secondary-foreground">
                          {hint.tip}
                        </p>
                      </li>
                    ))}
                  </ol>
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
              index={5}
              icon={
                <IconBadge tone="slate">
                  <ClipboardList />
                </IconBadge>
              }
              title="Working preferences"
              tag="objections"
              subtitle="Deal-breakers, location, sponsorship, and availability."
            >
              <dl className="grid grid-cols-1 gap-x-8 gap-y-6 sm:grid-cols-2">
                {logisticsEntries.map((entry) => {
                  // Deal breakers can run long — span both columns so they
                  // don't crowd the smaller fields next to them.
                  const fullWidth = entry.label === 'Deal Breakers';
                  return (
                    <div
                      key={entry.label}
                      className={`border-l-2 border-primary/40 pl-4 ${fullWidth ? 'sm:col-span-2' : ''}`}
                    >
                      <dt className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
                        {entry.label}
                      </dt>
                      <dd className="mt-2 text-[16px] font-semibold leading-snug text-foreground">
                        {String(entry.value)}
                      </dd>
                    </div>
                  );
                })}
              </dl>
            </PersonaSectionRow>
          );
        })()}

        {salaryTargetRole && (
          <PersonaSectionRow
            index={6}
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
            index={7}
            icon={
              <IconBadge tone="slate">
                <BarChart3 />
              </IconBadge>
            }
            title="Market outlook"
            subtitle="The industries where your current profile appears most viable."
          >
            <div className="space-y-6">
              {market_view.recommendation && (
                <p className="border-l-2 border-primary/40 pl-4 text-[14px] leading-relaxed text-foreground">
                  {market_view.recommendation}
                </p>
              )}

              {(() => {
                const maxJobCount = Math.max(...market_view.industries.map(it => it.job_count_90d ?? 0), 1);
                return (
                  <ol className="divide-y divide-border-light">
                    {market_view.industries.map((item, i) => {
                      const style = OPPORTUNITY_STYLE[item.opportunity_label] ?? OPPORTUNITY_STYLE.tough;
                      const label = OPPORTUNITY_LABEL_DISPLAY[item.opportunity_label] ?? item.opportunity_label;
                      const jobs = item.job_count_90d ?? 0;
                      const barPct = Math.max(2, Math.round((jobs / maxJobCount) * 100));
                      return (
                        <li
                          key={`mv-${i}`}
                          className="grid grid-cols-[44px_minmax(0,1fr)] gap-x-5 py-5 first:pt-0 last:pb-0 sm:grid-cols-[56px_minmax(0,1fr)] sm:gap-x-7"
                        >
                          <span
                            className="font-serif text-[28px] sm:text-[34px] font-medium leading-none tabular-nums text-foreground/25 select-none"
                            aria-hidden
                          >
                            {String(i + 1).padStart(2, '0')}
                          </span>

                          <div className="min-w-0">
                            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                              {onSearchIndustry ? (
                                <Button
                                  variant="link"
                                  onClick={() => onSearchIndustry(item.industry_name)}
                                  className="h-auto cursor-pointer p-0 text-left text-[17px] sm:text-[18px] font-semibold leading-snug text-foreground hover:text-primary hover:underline"
                                  title={`Search for companies in ${item.industry_name}`}
                                >
                                  {item.industry_name}
                                </Button>
                              ) : (
                                <h4 className="text-[17px] sm:text-[18px] font-semibold leading-snug text-foreground">
                                  {item.industry_name}
                                </h4>
                              )}

                              <span className={`inline-flex items-center gap-1.5 font-card text-[10px] font-semibold uppercase tracking-[0.14em] ${style.text}`}>
                                <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} aria-hidden />
                                {label}
                              </span>
                            </div>

                            <p className="mt-2 text-[13px] leading-relaxed text-secondary-foreground">
                              {item.market_hint}
                            </p>

                            {/* Job-count bar — relative to the busiest industry in this list */}
                            {jobs > 0 && (
                              <div className="mt-3 flex items-center gap-3">
                                <div className="flex-1 h-[3px] overflow-hidden rounded-full bg-border-light">
                                  <div className={`h-full ${style.dot}`} style={{ width: `${barPct}%` }} />
                                </div>
                                <span className="shrink-0 font-card text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground tabular-nums">
                                  {jobs} {jobs === 1 ? 'job' : 'jobs'} · 90d
                                </span>
                              </div>
                            )}

                            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 font-card text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                              <span>
                                {item.activity === "active_hiring" ? "Active hiring" :
                                 item.activity === "some_hiring" ? "Some hiring" :
                                 item.activity === "limited" ? "Limited" : "No data"}
                              </span>
                              {item.employer_count != null && item.employer_count > 0 && (
                                <span className="tabular-nums">
                                  · {item.employer_count} employer{item.employer_count !== 1 ? "s" : ""}
                                </span>
                              )}
                            </div>
                          </div>
                        </li>
                      );
                    })}
                  </ol>
                );
              })()}
            </div>
          </PersonaSectionRow>
        )}

        {/* ─── FOOTER row ─────────────────────────────────────────────── */}
        <div className="px-4 py-5 sm:px-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="text-[11px] font-semibold uppercase tracking-[0.12em] font-card text-muted-foreground">
              Generated {todayLabel}
            </div>
            <Button
              onClick={handleRetry}
              className="gap-2 cursor-pointer bg-primary hover:bg-primary-hover text-white"
            >
              <RefreshCw size={16} />
              Regenerate persona
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PortfolioRenderer;
