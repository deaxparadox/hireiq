// frontend/components/settings/DiscoverModal.tsx
// Full-screen discover modal - shows matching companies directly

"use client";

import React, { useMemo, useState, useEffect, useCallback, useRef } from 'react';
import { X, Building2, Sparkles, Target, RefreshCw, SlidersHorizontal, ChevronDown } from 'lucide-react';
import { safeSetItem } from '@/lib/safeStorage';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useAuth } from '../../hooks/useAuth';
import { useCompanySave } from '../../hooks/useCompanySave';
import { useSavedCompanyIds } from '../../hooks/useSavedCompanyIds';
import { useToast } from '../ui/Toast';
import { debugError } from '../../lib/debugLog';
import OpportunityCard from '../opportunities/OpportunityCard';
import OpportunityCardSkeleton from '../opportunities/OpportunityCardSkeleton';
import InlineErrorState from '../custom-ui/InlineErrorState';
import MatchesEmptyState from '../custom-ui/MatchesEmptyState';
import MatchesOnboarding from '../custom-ui/MatchesOnboarding';
import SignupNudgeModal from '../custom-ui/SignupNudgeModal';
import { Spinner } from '../custom-ui/ios-spinner';
import { NudgeReason, NUDGE_REASONS } from '../../constants/nudgeReasons';
import { requireAuth } from '../../lib/authGuard';
import type { Company } from '../../types';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';
import { useProfileOptional } from '@/contexts/ProfileContext';

/**
 * DiscoverModal - Curated inbox of top company matches
 *
 * Single Responsibility: Show curated company matches (no search/filter)
 * - Authenticated users: See 8 best-match companies with prominent "Why you match"
 * - Anonymous users: See empty state with CTA to sign up or explore
 * - First-time users see onboarding banner explaining the experience
 */
interface DiscoverModalProps {
  isOpen: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onNavigateToAuth?: () => void;
  embedInPage?: boolean;
  backRoute?: string;
}

const MATCHES_CACHE_KEY = 'matches_cache';
const MATCHES_HASH_KEY = 'matches_profile_hash';
const DISCOVER_MATCHES_CACHE_VERSION = 'v1';

type CompanySizeFilter = 'startup' | 'mid' | 'enterprise';
type PostedDateFilter = '24h' | '7d' | '30d';
type WorkModeFilter = 'remote' | 'hybrid' | 'onsite';

function getProfileHash(profile: Record<string, unknown>): string {
  const key = [
    profile?.target_role,
    profile?.target_industry,
    profile?.target_location,
    profile?.remote_preference,
    profile?.experience_level,
  ].join('|');
  let hash = 0;
  for (let i = 0; i < key.length; i++) {
    hash = ((hash << 5) - hash) + key.charCodeAt(i);
    hash |= 0;
  }
  return String(hash);
}

const DiscoverModal: React.FC<DiscoverModalProps> = ({ isOpen, onClose, onNewChat, onNavigateToAuth, embedInPage }) => {
  // State for companies view (no viewMode needed - always show companies directly)
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(false);
  /** False until first load path finishes (cache or network) — avoids empty “No companies” flash before useEffect/fetch. */
  const [matchesDataReady, setMatchesDataReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const profileCtx = useProfileOptional();
  const profile = profileCtx?.profile ?? {};
  // Ref so fetchCompanies can read the latest profile without it being a reactive dep.
  // Profile changes as it loads ({}→partial→full), and having it as a useCallback dep
  // would recreate fetchCompanies on each update, triggering 3-5 abort+retry cycles.
  const profileRef = useRef(profile);
  profileRef.current = profile;
  const { savedCompanyIds, setSavedCompanyIds, refetchSavedCompanies: fetchSavedCompanies } = useSavedCompanyIds(isOpen);
  // Nudge modal state for conversion flow
  // Using centralized NudgeReason type for type safety and consistency
  const [showNudgeModal, setShowNudgeModal] = useState(false);
  const [nudgeReason, setNudgeReason] = useState<NudgeReason>(NUDGE_REASONS.SAVE);
  const [nudgeCompanyName, setNudgeCompanyName] = useState<string | undefined>();

  // Helper to show nudge modal with reason and optional company context
  const showNudge = useCallback((reason: NudgeReason, companyName?: string) => {
    setNudgeReason(reason);
    setNudgeCompanyName(companyName);
    setShowNudgeModal(true);
  }, []);
  const { session, loading: authLoading } = useAuth();
  const toast = useToast();
  const matchesCacheKey = session?.user?.id
    ? `discover-matches:${DISCOVER_MATCHES_CACHE_VERSION}:${session.user.id}`
    : null;

  // Loading steps for "less minimal" aesthetic
  const [loadingStep, setLoadingStep] = useState(0);
  const LOADING_STEPS = [
    "Analyzing your career profile...",
    "Searching target industries...",
    "Ranking 2,000+ companies...",
    "Curating your personalized inbox..."
  ];

  // Client-side filters (in-memory; no refetch)
  const [industryFilters, setIndustryFilters] = useState<string[]>([]);
  const [companySizeFilters, setCompanySizeFilters] = useState<CompanySizeFilter[]>([]);
  const [minSalary, setMinSalary] = useState<number | ''>('');
  const [maxSalary, setMaxSalary] = useState<number | ''>('');
  const [postedDate, setPostedDate] = useState<PostedDateFilter | ''>('');
  const [workModes, setWorkModes] = useState<WorkModeFilter[]>([]);
  const [filtersOpen, setFiltersOpen] = useState(false);

  const hasActiveFilters =
    industryFilters.length > 0 ||
    companySizeFilters.length > 0 ||
    workModes.length > 0 ||
    postedDate !== '' ||
    minSalary !== '' ||
    maxSalary !== '';

  const toggleWorkMode = useCallback((mode: WorkModeFilter) => {
    setWorkModes((prev) => (prev.includes(mode) ? prev.filter((m) => m !== mode) : [...prev, mode]));
  }, []);

  const toggleCompanySize = useCallback((size: CompanySizeFilter) => {
    setCompanySizeFilters((prev) => (prev.includes(size) ? prev.filter((s) => s !== size) : [...prev, size]));
  }, []);

  const clearAllFilters = useCallback(() => {
    setIndustryFilters([]);
    setCompanySizeFilters([]);
    setMinSalary('');
    setMaxSalary('');
    setPostedDate('');
    setWorkModes([]);
  }, []);

  const industriesInResults = useMemo(() => {
    const values = new Set<string>();
    companies.forEach((c) => {
      const industry = (c.industry || 'Unknown').trim();
      if (industry) values.add(industry);
    });
    return Array.from(values).sort((a, b) => a.localeCompare(b));
  }, [companies]);

  const inferCompanySize = useCallback((company: Company): CompanySizeFilter | null => {
    const min = company.employees_min;
    const max = company.employees_max;
    const upper = max ?? min;
    if (upper == null) return null;
    if (upper < 50) return 'startup';
    if (upper < 1000) return 'mid';
    return 'enterprise';
  }, []);

  const getBestJob = useCallback((company: Company) => {
    return company.matching_jobs?.[0] ?? null;
  }, []);

  const getJobSalaryRange = useCallback((company: Company): { min?: number; max?: number } => {
    const job = getBestJob(company);
    return { min: job?.salary_min_usd, max: job?.salary_max_usd };
  }, [getBestJob]);

  const getJobDate = useCallback((company: Company): Date | null => {
    const job = getBestJob(company);
    const raw = job?.posted_at || job?.last_seen_at || job?.first_seen_at;
    if (!raw) return null;
    const d = new Date(raw);
    return Number.isNaN(d.getTime()) ? null : d;
  }, [getBestJob]);

  const inferWorkMode = useCallback((company: Company): WorkModeFilter | null => {
    const job = getBestJob(company);
    const haystack = [
      job?.location,
      job?.title,
      ...(job?.tags ?? []),
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();

    if (!haystack) return null;
    if (haystack.includes('remote')) return 'remote';
    if (haystack.includes('hybrid')) return 'hybrid';
    if (haystack.includes('onsite') || haystack.includes('on-site') || haystack.includes('on site')) return 'onsite';
    return null;
  }, [getBestJob]);

  const filteredCompanies = useMemo(() => {
    const now = Date.now();
    const salaryMin = typeof minSalary === 'number' ? minSalary : undefined;
    const salaryMax = typeof maxSalary === 'number' ? maxSalary : undefined;

    const postedCutoffMs =
      postedDate === '24h' ? 24 * 60 * 60 * 1000 :
      postedDate === '7d' ? 7 * 24 * 60 * 60 * 1000 :
      postedDate === '30d' ? 30 * 24 * 60 * 60 * 1000 :
      null;

    return companies.filter((company) => {
      // 1) Industry
      if (industryFilters.length > 0) {
        const industry = (company.industry || 'Unknown').trim();
        if (!industryFilters.includes(industry)) return false;
      }

      // 2) Company size
      if (companySizeFilters.length > 0) {
        const size = inferCompanySize(company);
        if (size && !companySizeFilters.includes(size)) return false;
        // If unknown size, keep it (don’t hide by default)
      }

      // 3) Salary (keep companies with no salary data)
      if (salaryMin != null || salaryMax != null) {
        const { min: sMin, max: sMax } = getJobSalaryRange(company);
        if (sMin == null && sMax == null) {
          // show by default
        } else {
          const effectiveMin = sMin ?? sMax;
          const effectiveMax = sMax ?? sMin;
          if (salaryMin != null && effectiveMax != null && effectiveMax < salaryMin) return false;
          if (salaryMax != null && effectiveMin != null && effectiveMin > salaryMax) return false;
        }
      }

      // 4) Posted date (keep companies with no date data)
      if (postedCutoffMs != null) {
        const d = getJobDate(company);
        if (d) {
          if (now - d.getTime() > postedCutoffMs) return false;
        }
      }

      // 5) Work mode (keep companies with unknown work mode)
      if (workModes.length > 0) {
        const mode = inferWorkMode(company);
        if (mode && !workModes.includes(mode)) return false;
      }

      return true;
    });
  }, [
    companies,
    companySizeFilters,
    getJobDate,
    getJobSalaryRange,
    industryFilters,
    inferCompanySize,
    inferWorkMode,
    maxSalary,
    minSalary,
    postedDate,
    workModes,
  ]);

  // Split filtered companies into direct matches (Channel A/B) and exploratory (Channel C)
  const [directMatches, exploratoryMatches] = useMemo(() => {
    const direct: typeof filteredCompanies = [];
    const exploratory: typeof filteredCompanies = [];
    for (const c of filteredCompanies) {
      if (c._source_channel === 'C' || c.tier_c_fallback) {
        exploratory.push(c);
      } else {
        direct.push(c);
      }
    }
    return [direct, exploratory];
  }, [filteredCompanies]);

  const [showExploratory, setShowExploratory] = useState(false);

  useEffect(() => {
    if (loading) {
      const interval = setInterval(() => {
        setLoadingStep(prev => (prev + 1) % LOADING_STEPS.length);
      }, 2000);
      return () => clearInterval(interval);
    } else {
      setLoadingStep(0);
    }
  }, [loading]);


  // CA.6: Removed unused profile fetch (userSkills state was set but never
  // read — Sprint 3b "Apply Now tag highlighting" never wired through).

  // P3.3: Save logic extracted to shared useCompanySave hook.
  const { toggleSaveCompany } = useCompanySave({
    savedCompanyIds,
    setSavedCompanyIds,
    fetchSavedCompanies,
    analyticsExtra: { source: 'discover' },
  });

  const readCachedCompanies = useCallback((): Company[] | null => {
    if (!matchesCacheKey || typeof window === 'undefined') return null;
    try {
      const raw = sessionStorage.getItem(matchesCacheKey);
      if (!raw) return null;
      const parsed = JSON.parse(raw) as { companies?: Company[] } | null;
      return Array.isArray(parsed?.companies) ? parsed.companies : null;
    } catch {
      sessionStorage.removeItem(matchesCacheKey);
      return null;
    }
  }, [matchesCacheKey]);

  const writeCachedCompanies = useCallback((nextCompanies: Company[]) => {
    if (!matchesCacheKey) return;
    // Audit CR-14: safeSetItem swallows QuotaExceededError (Safari
    // private mode) so a cache-miss on browse never escalates to
    // a render error.
    safeSetItem('session', matchesCacheKey, JSON.stringify({ companies: nextCompanies }));
  }, [matchesCacheKey]);

  const handleSaveCompany = async (company: Company) => {
    // Auth gating stays here: discover page shows the signup nudge modal,
    // not a toast like chat does.
    if (!requireAuth(session, () => showNudge(NUDGE_REASONS.SAVE, company.name))) {
      return;
    }

    await toggleSaveCompany(company, {
      origin: 'matches',
      chatId: 'browse',
      searchQuery: 'Curated matches',
      intent: 'browse_companies',
    });
  };

  // Fetch curated companies from Supabase with enrichment
  // Uses best_match sort and limit=8 for curated inbox feel
  const fetchCompanies = useCallback(async (forceRefresh = false, signal?: AbortSignal) => {
    const markMatchesReady = () => {
      if (!signal?.aborted) {
        setMatchesDataReady(true);
      }
    };
    // Read profile from ref so profile changes don't recreate this callback and
    // trigger abort+retry cycles. The ref is kept current on every render above.
    const currentHash = getProfileHash(profileRef.current);

    if (!forceRefresh) {
      try {
        const cachedHash = sessionStorage.getItem(MATCHES_HASH_KEY);
        const cachedData = sessionStorage.getItem(MATCHES_CACHE_KEY);
        if (cachedHash === currentHash && cachedData) {
          const cached = JSON.parse(cachedData);
          // Guard: don't serve empty-array cache entries — they were written during
          // a failed/empty fetch (e.g. profile not yet loaded) and would show
          // "No companies found" before the real data arrives.
          if (Array.isArray(cached) && cached.length > 0) {
            setCompanies(cached);
            markMatchesReady();
            return;
          }
        }
      } catch {
        // cache corrupt — fall through to fetch
      }
    }

    setLoading(true);
    setError(null);

    try {
      // P3.6: apiClient sends auth via httpOnly session cookie
      const data = await apiClient<{ data?: Company[] }>('/companies/browse?limit=8&sort=best_match', {
        method: 'GET',
        signal,
      });
      // TD1-7: List endpoints return {data, count}.
      const companies = data?.data || [];
      setCompanies(companies);
      // Only cache non-empty results — empty arrays would poison the cache for
      // subsequent loads when the profile hasn't finished loading yet.
      if (companies.length > 0) {
        try {
          sessionStorage.setItem(MATCHES_CACHE_KEY, JSON.stringify(companies));
          sessionStorage.setItem(MATCHES_HASH_KEY, currentHash);
        } catch {
          // sessionStorage full — skip silently
        }
      }
    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Error fetching companies:', err);
      setError('Unable to load companies');
      setCompanies([]);
    } finally {
      setLoading(false);
      markMatchesReady();
    }
  }, [session?.access_token]); // profile removed: read via profileRef to prevent fetch cascade

  // Fetch companies when modal opens (for authenticated users)
  // No viewMode check needed - go directly to companies
  useEffect(() => {
    if (isOpen && session?.access_token) {
      setMatchesDataReady(false);
      const controller = new AbortController();
      const cachedCompanies = readCachedCompanies();
      if (cachedCompanies && cachedCompanies.length > 0) {
        setCompanies(cachedCompanies);
        setError(null);
        setLoading(false);
        setMatchesDataReady(true);
        return;
      }
      fetchCompanies(false, controller.signal);
      return () => controller.abort();
    }
  }, [isOpen, session?.access_token, fetchCompanies, readCachedCompanies]);

  // Clear transient errors when modal closes, but keep the fetched matches cache
  // so switching away and back to Matches can restore immediately.
  useEffect(() => {
    if (!isOpen) {
      setError(null);
    }
  }, [isOpen]);

  useEffect(() => {
    if (!authLoading && !session?.access_token) {
      setCompanies([]);
      setError(null);
      setLoading(false);
      setMatchesDataReady(true);
    }
  }, [authLoading, session?.access_token]);

  if (!isOpen) return null;

  const matchesShowsLoading =
    authLoading || (Boolean(session?.access_token) && (!matchesDataReady || loading));

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'overflow-hidden',
  });

  return (
    <div className={`${wrapperClass} ${embedInPage ? 'bg-landing-bg' : ''}`}>
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          <Target className="w-5 h-5" strokeWidth={1.5} />
        </div>
        <div className="section-header-text">
          <h1 className="section-header-title">Matches</h1>
          <p className="section-header-subtitle">Companies that match your profile and goals.</p>
        </div>
        {session?.access_token && (
          <div className="flex items-center gap-1.5">
            
            <Button
              variant="ghost"
              size="icon"
              type="button"
              onClick={() => fetchCompanies(true)}
              aria-label="Refresh matches"
              className="text-muted-foreground hover:text-foreground [&_svg]:size-auto"
            >
              <RefreshCw className="w-4 h-4" />
            </Button>
          </div>
        )}
        {!embedInPage && (
          <Button variant="ghost" size="icon" type="button" onClick={onClose} aria-label="Close" className="section-header-close [&_svg]:size-auto">
            <X className="w-5 h-5" />
          </Button>
        )}
      </header>

      {/* Signup Nudge Modal - shown when anonymous user tries gated actions */}
      <SignupNudgeModal
        isOpen={showNudgeModal}
        onClose={() => setShowNudgeModal(false)}
        onSignUp={() => {
          setShowNudgeModal(false);
          onNavigateToAuth?.();
        }}
        reason={nudgeReason}
        companyName={nudgeCompanyName}
      />

      {/* Main Content - conditional rendering based on auth */}
      <div className="flex-1 overflow-hidden">
        {/* Anonymous users: Show empty state ONLY */}
        {!session?.access_token && (
          <div className="h-full flex items-center justify-center p-6 md:p-12 bg-landing-bg">
            <MatchesEmptyState
              onSignUp={() => onNavigateToAuth?.()}
              onExplore={() => {
                onClose();
                onNewChat();
              }}
            />
          </div>
        )}

        {/* Authenticated users: Show curated matches directly */}
        {session?.access_token && (
          <div className="h-full flex flex-col bg-landing-bg">
            {/* Companies Grid — horizontal inset matches Shortlist (SavedCompaniesKanban); full width, no max-w so cards align with pipeline pages */}
            <div className="flex-1 overflow-y-auto px-16 md:px-12 py-2">
              <div className="w-full min-w-0">
                {/* Filters Modal */}
                <Dialog open={filtersOpen} onOpenChange={setFiltersOpen}>
                  <DialogContent className="max-w-4xl">
                    <DialogHeader className="pr-10">
                      <div className="flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2">
                          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-border-light bg-background">
                            <SlidersHorizontal className="h-4 w-4 text-muted-foreground" />
                          </div>
                          <div className="leading-tight">
                            <DialogTitle className="font-card">Filters</DialogTitle>
                            <div className="text-[13px] font-semibold text-secondary-foreground font-card">
                              {filteredCompanies.length} results
                            </div>
                          </div>
                        </div>

                        <Button
                          variant="ghost"
                          onClick={clearAllFilters}
                          disabled={!hasActiveFilters}
                          className="h-9 px-3 text-[12px] font-medium hover:bg-transparent hover:opacity-80 text-muted-foreground disabled:opacity-40"
                        >
                          Clear all
                        </Button>
                      </div>
                    </DialogHeader>

                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-12">
                      {/* Industry */}
                      <div className="lg:col-span-4">
                        <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground font-card">
                          Industry
                        </label>
                        <div className="relative">
                          <select
                            className="h-10 w-full appearance-none rounded-lg border border-border bg-background pl-3 pr-10 text-[13px] text-foreground"
                            value={industryFilters[0] ?? ''}
                            onChange={(e) => setIndustryFilters(e.target.value ? [e.target.value] : [])}
                          >
                            <option value="">All</option>
                            {industriesInResults.map((ind) => (
                              <option key={ind} value={ind}>{ind}</option>
                            ))}
                          </select>
                          <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                        </div>
                      </div>

                      {/* Posted date */}
                      <div className="lg:col-span-3">
                        <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground font-card">
                          Posted
                        </label>
                        <div className="relative">
                          <select
                            className="h-10 w-full appearance-none rounded-lg border border-border bg-background pl-3 pr-10 text-[13px] text-foreground"
                            value={postedDate}
                            onChange={(e) => setPostedDate((e.target.value as PostedDateFilter) || '')}
                          >
                            <option value="">Any</option>
                            <option value="24h">Last 24h</option>
                            <option value="7d">Last 7 days</option>
                            <option value="30d">Last 30 days</option>
                          </select>
                          <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                        </div>
                      </div>

                      {/* Salary */}
                      <div className="lg:col-span-5">
                        <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground font-card">
                          Salary (USD)
                        </label>
                        <div className="flex items-center gap-2">
                          <input
                            type="number"
                            inputMode="numeric"
                            placeholder="Min"
                            className="h-10 w-full rounded-lg border border-border bg-background px-3 text-[13px] text-foreground"
                            value={minSalary}
                            onChange={(e) => setMinSalary(e.target.value ? Number(e.target.value) : '')}
                          />
                          <span className="text-muted-foreground text-[12px]">–</span>
                          <input
                            type="number"
                            inputMode="numeric"
                            placeholder="Max"
                            className="h-10 w-full rounded-lg border border-border bg-background px-3 text-[13px] text-foreground"
                            value={maxSalary}
                            onChange={(e) => setMaxSalary(e.target.value ? Number(e.target.value) : '')}
                          />
                        </div>
                      </div>

                      {/* Company size pills */}
                      <div className="lg:col-span-6">
                        <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground font-card">
                          Company size
                        </label>
                        <div className="flex flex-wrap gap-2">
                          {([
                            { key: 'startup', label: 'Startup (<50)' },
                            { key: 'mid', label: 'Mid-market (50–1000)' },
                            { key: 'enterprise', label: 'Enterprise (1000+)' },
                          ] as const).map((opt) => {
                            const active = companySizeFilters.includes(opt.key);
                            return (
                              <button
                                key={opt.key}
                                type="button"
                                onClick={() => toggleCompanySize(opt.key)}
                                className={`h-10 rounded-full border px-3 text-[12px] font-semibold transition-colors font-card ${
                                  active
                                    ? 'border-primary/25 bg-primary/10 text-primary'
                                    : 'border-border bg-background text-secondary-foreground hover:border-primary/25'
                                }`}
                              >
                                {opt.label}
                              </button>
                            );
                          })}
                        </div>
                      </div>

                      {/* Work mode pills */}
                      <div className="lg:col-span-6">
                        <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground font-card">
                          Work mode
                        </label>
                        <div className="flex flex-wrap gap-2">
                          {([
                            { key: 'remote', label: 'Remote' },
                            { key: 'hybrid', label: 'Hybrid' },
                            { key: 'onsite', label: 'Onsite' },
                          ] as const).map((opt) => {
                            const active = workModes.includes(opt.key);
                            return (
                              <button
                                key={opt.key}
                                type="button"
                                onClick={() => toggleWorkMode(opt.key)}
                                className={`h-10 rounded-full border px-3 text-[12px] font-semibold transition-colors font-card ${
                                  active
                                    ? 'border-primary/25 bg-primary/10 text-primary'
                                    : 'border-border bg-background text-secondary-foreground hover:border-primary/25'
                                }`}
                              >
                                {opt.label}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center justify-between border-t pt-3 text-[12px] text-muted-foreground font-card">
                      <span>Filters apply locally (no refetch).</span>
                      <span>Result update: ± {filteredCompanies.length}</span>
                    </div>
                  </DialogContent>
                </Dialog>

                {/* Loading State with Skeleton */}
                {matchesShowsLoading && (
                  <div className="space-y-8 animate-fade-in">
                    <div className="flex flex-col items-center justify-center pt-8 pb-4">
                      {/* New Minimal Circular Loader (iOS Style) */}
                      <div className="relative mb-8 flex justify-center">
                        <Spinner size="xl" className="text-primary" />
                      </div>
                      
                      <div className="text-center space-y-3 max-w-xs mx-auto">
                        <h3 className="text-sm font-bold uppercase tracking-widest font-card text-foreground">
                          Personalizing matches
                        </h3>
                        
                        {/* Progress Bar Container */}
                        <div className="w-full h-1 rounded-full overflow-hidden relative bg-border-light">
                          <div 
                            className="absolute top-0 left-0 h-full bg-primary transition-all duration-700 ease-out rounded-full"
                            style={{ width: `${((loadingStep + 1) / LOADING_STEPS.length) * 100}%` }}
                          />
                        </div>

                        <p className="text-[13px] text-primary font-semibold animate-pulse font-card">
                          {LOADING_STEPS[loadingStep]}
                        </p>
                        <p className="text-[11px] font-medium italic mt-1 leading-relaxed font-card text-muted-foreground">
                          Our AI is curating the best targets for your profile based on your targets & experience...
                        </p>
                      </div>
                    </div>

                    {/* Skeleton grid - 8 skeletons for curated feel */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-start opacity-60 transition-opacity">
                      {Array.from({ length: 8 }).map((_, i) => (
                        <OpportunityCardSkeleton key={i} compact />
                      ))}
                    </div>
                  </div>
                )}

                {/* Error State */}
                {error && !matchesShowsLoading && (
                  <InlineErrorState
                    title="Could not load company matches"
                    message={error}
                    onRetry={() => fetchCompanies(true)}
                    className="my-6"
                  />
                )}

                {/* Empty State */}
                {!matchesShowsLoading && !error && companies.length === 0 && !!session?.access_token && matchesDataReady && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 mx-auto mb-4 opacity-40 text-muted-foreground" />
                    <p className="text-muted-foreground">No companies found</p>
                  </div>
                )}
                
                {/* Filters toolbar (open modal) */}
                {!matchesShowsLoading && !error && companies.length > 0 && (
                  <div className="mb-3 flex items-center justify-between">
                    <div className="text-[13px] font-semibold text-secondary-foreground font-card">
                      {filteredCompanies.length} results
                    </div>
                    <div className="flex items-center gap-2">
                      {hasActiveFilters && (
                        <Button
                          variant="ghost"
                          onClick={clearAllFilters}
                          className="h-9 px-3 text-[12px] font-medium hover:bg-transparent hover:opacity-80 text-muted-foreground"
                        >
                          Clear
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        onClick={() => setFiltersOpen(true)}
                        className="h-7 px-3 text-[12px] font-semibold hover:bg-transparent"
                      >
                        <SlidersHorizontal className="mr-2 h-4 w-4" />
                        Filters
                      </Button>
                    </div>
                  </div>
                )}

                {/* Companies Grid with OpportunityCard - prominent match reasons */}
                {!matchesShowsLoading && filteredCompanies.length > 0 && (
                  <>
                    {/* Direct matches (Channel A/B) */}
                    {directMatches.length > 0 && (
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-start">
                        {directMatches.map((company, index) => {
                          const companyId = company.company_id || company.id || company.name;
                          return (
                            <OpportunityCard
                              key={company.id || company.company_id || `${company.name}-${index}`}
                              compact
                              opportunity={{
                                ...company,
                                type: 'company',
                                industry: company.industry || 'Unknown',
                                whyYouFit: company.match_reasons?.[0],
                                positioningAdvice: company.positioning_advice,
                              } as Company}
                              onSave={handleSaveCompany}
                              isSaved={savedCompanyIds.includes(companyId)}
                              showMatchReasonsProminent={true}
                              onCardClick={() => {
                                if (company.website) {
                                  window.open(
                                    company.website.startsWith('http')
                                      ? company.website
                                      : `https://${company.website}`,
                                    '_blank',
                                    'noopener,noreferrer'
                                  );
                                }
                              }}
                            />
                          );
                        })}
                      </div>
                    )}

                    {/* Exploratory matches (Channel C) — behind toggle when direct matches exist */}
                    {exploratoryMatches.length > 0 && directMatches.length > 0 && (
                      <div className="mt-6">
                        <button
                          onClick={() => setShowExploratory(!showExploratory)}
                          className="flex items-center gap-2 mx-auto px-4 py-2 text-sm font-medium text-muted-foreground hover:text-foreground transition-colors"
                        >
                          <Target size={16} />
                          <span>
                            {showExploratory ? 'Hide' : 'Show'} {exploratoryMatches.length} exploratory match{exploratoryMatches.length !== 1 ? 'es' : ''}
                          </span>
                          <ChevronDown size={14} className={`transition-transform ${showExploratory ? 'rotate-180' : ''}`} />
                        </button>
                        {showExploratory && (
                          <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-start opacity-80">
                            {exploratoryMatches.map((company, index) => {
                              const companyId = company.company_id || company.id || company.name;
                              return (
                                <OpportunityCard
                                  key={company.id || company.company_id || `${company.name}-exp-${index}`}
                                  compact
                                  opportunity={{
                                    ...company,
                                    type: 'company',
                                    industry: company.industry || 'Unknown',
                                    whyYouFit: company.match_reasons?.[0],
                                    positioningAdvice: company.positioning_advice,
                                  } as Company}
                                  onSave={handleSaveCompany}
                                  isSaved={savedCompanyIds.includes(companyId)}
                                  showMatchReasonsProminent={true}
                                  onCardClick={() => {
                                    if (company.website) {
                                      window.open(
                                        company.website.startsWith('http')
                                          ? company.website
                                          : `https://${company.website}`,
                                        '_blank',
                                        'noopener,noreferrer'
                                      );
                                    }
                                  }}
                                />
                              );
                            })}
                          </div>
                        )}
                      </div>
                    )}

                    {/* When all results are exploratory (no direct matches) show them directly */}
                    {directMatches.length === 0 && exploratoryMatches.length > 0 && (
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-start opacity-80">
                        {exploratoryMatches.map((company, index) => {
                          const companyId = company.company_id || company.id || company.name;
                          return (
                            <OpportunityCard
                              key={company.id || company.company_id || `${company.name}-fallback-${index}`}
                              compact
                              opportunity={{
                                ...company,
                                type: 'company',
                                industry: company.industry || 'Unknown',
                                whyYouFit: company.match_reasons?.[0],
                                positioningAdvice: company.positioning_advice,
                              } as Company}
                              onSave={handleSaveCompany}
                              isSaved={savedCompanyIds.includes(companyId)}
                              showMatchReasonsProminent={true}
                              onCardClick={() => {
                                if (company.website) {
                                  window.open(
                                    company.website.startsWith('http')
                                      ? company.website
                                      : `https://${company.website}`,
                                    '_blank',
                                    'noopener,noreferrer'
                                  );
                                }
                              }}
                            />
                          );
                        })}
                      </div>
                    )}
                  </>
                )}

                {/* Results count - Premium Badge Design */}
                {!matchesShowsLoading && filteredCompanies.length > 0 && (
                  <div className="mt-8 flex justify-center">
                    <div
                      className="inline-flex items-center gap-2.5 rounded-full border px-5 py-2.5 shadow-[0_10px_24px_rgba(15,23,42,0.10),inset_0_1px_0_rgba(255,255,255,0.85)] transition-all font-card border-border bg-card/95 backdrop-blur-sm"
                    >
                      <span className="text-sm font-semibold text-secondary-foreground">
                        {directMatches.length > 0
                          ? `${directMatches.length} Match${directMatches.length !== 1 ? 'es' : ''} Found`
                          : `${filteredCompanies.length} Match${filteredCompanies.length !== 1 ? 'es' : ''} Found`}
                      </span>
                      <div className="w-px h-4 bg-border-light"></div>
                      <div className="flex items-center gap-1.5 text-primary font-bold text-xs uppercase tracking-tight">
                        <span className="text-[14px]">✨</span>
                        <span>Personalized for you</span>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default DiscoverModal;
