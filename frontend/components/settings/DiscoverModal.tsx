// frontend/components/settings/DiscoverModal.tsx
// Full-screen discover modal - shows matching companies directly

"use client";

import React, { useState, useEffect, useCallback } from 'react';
import { X, Building2, Sparkles, Target, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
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
  const { session } = useAuth();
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
    if (!matchesCacheKey || typeof window === 'undefined') return;
    sessionStorage.setItem(matchesCacheKey, JSON.stringify({ companies: nextCompanies }));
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
    const currentHash = getProfileHash(profile);

    if (!forceRefresh) {
      try {
        const cachedHash = sessionStorage.getItem(MATCHES_HASH_KEY);
        const cachedData = sessionStorage.getItem(MATCHES_CACHE_KEY);
        if (cachedHash === currentHash && cachedData) {
          setCompanies(JSON.parse(cachedData));
          markMatchesReady();
          return;
        }
      } catch {
        // cache corrupt — fall through to fetch
      }
    }

    setLoading(true);
    setError(null);

    try {
      // P3.6: apiClient sends auth via httpOnly session cookie
      const data = await apiClient<{ data?: Company[] }>('/api/companies/browse?limit=8&sort=best_match', {
        method: 'GET',
        signal,
      });
      // TD1-7: List endpoints return {data, count}.
      const companies = data.data || [];
      setCompanies(companies);
      try {
        sessionStorage.setItem(MATCHES_CACHE_KEY, JSON.stringify(companies));
        sessionStorage.setItem(MATCHES_HASH_KEY, currentHash);
      } catch {
        // sessionStorage full — skip silently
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
  }, [session?.access_token, profile]);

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
    if (!session?.access_token) {
      setCompanies([]);
      setError(null);
      setLoading(false);
      setMatchesDataReady(true);
    }
  }, [session?.access_token]);

  if (!isOpen) return null;

  const matchesShowsLoading =
    Boolean(session?.access_token) && (!matchesDataReady || loading);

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
            <div className="flex-1 overflow-y-auto px-16 md:px-12 py-5">
              <div className="w-full min-w-0">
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
                {!matchesShowsLoading && !error && companies.length === 0 && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 mx-auto mb-4 opacity-40 text-muted-foreground" />
                    <p className="text-muted-foreground">No companies found</p>
                  </div>
                )}

                {/* Companies Grid with OpportunityCard - prominent match reasons */}
                {!matchesShowsLoading && companies.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-start">
                    {companies.map((company, index) => {
                      const companyId = company.company_id || company.id || company.name;
                      return (
                        <OpportunityCard
                          key={company.id || company.company_id || `${company.name}-${index}`}
                          compact
                          opportunity={{
                            ...company,
                            type: 'company',
                            industry: company.industry || 'Unknown',
                            // Map enrichment fields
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

                {/* Results count - Premium Badge Design */}
                {!matchesShowsLoading && companies.length > 0 && (
                  <div className="mt-8 flex justify-center">
                    <div
                      className="inline-flex items-center gap-2.5 rounded-full border px-5 py-2.5 shadow-[0_10px_24px_rgba(15,23,42,0.10),inset_0_1px_0_rgba(255,255,255,0.85)] transition-all font-card border-border bg-card/95 backdrop-blur-sm"
                    >
                      <span className="text-sm font-semibold text-secondary-foreground">
                        {companies.length} Matches Found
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
