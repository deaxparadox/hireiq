// frontend/components/settings/DiscoverModal.tsx
// Full-screen discover modal - shows matching companies directly

"use client";

import React, { useState, useEffect, useCallback } from 'react';
import { X, Building2, Sparkles, Target } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { debugLog, debugError } from '../../lib/debugLog';
import CompaniesPanel from '../companies/CompaniesPanel';
import OpportunityCard from '../opportunities/OpportunityCard';
import OpportunityCardSkeleton from '../opportunities/OpportunityCardSkeleton';
import MatchesEmptyState from '../ui/MatchesEmptyState';
import MatchesOnboarding from '../ui/MatchesOnboarding';
import SignupNudgeModal from '../ui/SignupNudgeModal';
import { Spinner } from '../ui/ios-spinner';
import { NudgeReason, NUDGE_REASONS } from '../../constants/nudgeReasons';
import { requireAuth } from '../../lib/authGuard';
import { API_URL } from '@/lib/config';
import { trackEvent } from '@/lib/analytics';
import type { Company } from '../../types';
import { deriveIndustryDisplay } from '../opportunities/industryTranslator';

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

const DiscoverModal: React.FC<DiscoverModalProps> = ({ isOpen, onClose, onNewChat, onNavigateToAuth, embedInPage }) => {
  // State for companies view (no viewMode needed - always show companies directly)
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedCompanyIds, setSavedCompanyIds] = useState<string[]>([]);
  // Nudge modal state for conversion flow
  // Using centralized NudgeReason type for type safety and consistency
  const [showNudgeModal, setShowNudgeModal] = useState(false);
  const [nudgeReason, setNudgeReason] = useState<NudgeReason>(NUDGE_REASONS.SAVE);
  const [nudgeCompanyName, setNudgeCompanyName] = useState<string | undefined>();
  /** Sprint 3b Story 3: highlight job tags that match resume skills */
  const [userSkills, setUserSkills] = useState<string[]>([]);

  // Helper to show nudge modal with reason and optional company context
  const showNudge = useCallback((reason: NudgeReason, companyName?: string) => {
    setNudgeReason(reason);
    setNudgeCompanyName(companyName);
    setShowNudgeModal(true);
  }, []);
  const { session } = useAuth();
  const toast = useToast();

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

  // Fetch user's saved companies - extracted to allow re-syncing on errors
  const fetchSavedCompanies = useCallback(async () => {
    if (!session?.access_token) return;

    try {
      const response = await fetch(`${API_URL}/api/companies/saved`, {
        headers: {
          'Authorization': `Bearer ${session.access_token}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        // Extract company IDs from saved companies
        const list = data.companies || data.saved_companies || [];
        const ids = list.map(
          (c: any) => c.company_id || c.id || c.company_name || c.name
        );
        setSavedCompanyIds(ids);
        debugLog('📋 Loaded saved companies:', ids.length);
      }
    } catch (error) {
      debugError('Error fetching saved companies:', error);
    }
  }, [session?.access_token]);

  // Fetch saved companies when modal opens
  useEffect(() => {
    if (isOpen) {
      fetchSavedCompanies();
    }
  }, [isOpen, fetchSavedCompanies]);

  // Load skills for Apply Now tag highlighting (Sprint 3b Story 3)
  useEffect(() => {
    if (!isOpen || !session?.access_token) {
      setUserSkills([]);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`${API_URL}/user/profile`, {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });
        if (!res.ok || cancelled) return;
        const data = await res.json();
        const profile = data.profile || data;
        const raw = profile?.resume_skills;
        const list = Array.isArray(raw) ? raw.map((s: unknown) => String(s)) : [];
        if (!cancelled) setUserSkills(list);
      } catch {
        if (!cancelled) setUserSkills([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [isOpen, session?.access_token]);

  // Handle save/unsave company
  // Uses requireAuth helper for consistent auth gating across the app
  const handleSaveCompany = async (company: Company) => {
    if (!requireAuth(session, () => showNudge(NUDGE_REASONS.SAVE, company.name))) {
      return;
    }

    const companyId = company.company_id || company.id || company.name;
    const isCurrentlySaved = savedCompanyIds.includes(companyId);

    try {
      // At this point, requireAuth has validated session.access_token exists
      const accessToken = session!.access_token;

      if (isCurrentlySaved) {
        // Unsave company
        const response = await fetch(`${API_URL}/api/companies/saved/remove`, {
          method: 'DELETE',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${accessToken}`
          },
          body: JSON.stringify({
            company_name: company.name,
            chat_id: 'browse',
            source: 'db',
            company_id: company.company_id || company.id
          })
        });

        if (response.ok) {
          setSavedCompanyIds(prev => prev.filter(id => id !== companyId));
          debugLog('❌ Unsaved company:', company.name);
          toast.info('Company removed', `${company.name} removed from your list`);
        } else {
          const errorText = await response.text();
          debugError('Failed to unsave company:', errorText);
          // If company not found in DB, remove from local state to fix UI sync
          if (errorText.includes('not found')) {
            setSavedCompanyIds(prev => prev.filter(id => id !== companyId));
            toast.info('Company removed', `${company.name} removed from your list`);
          } else {
            // Other error - re-sync state and direct user to Saved section
            await fetchSavedCompanies();
            toast.warning('Manage in Saved', `${company.name} needs to be removed from your Saved section directly.`);
          }
        }
      } else {
        // ============================================================
        // SAVE COMPANY FROM MATCHES/BROWSE VIEW (2026-01-22)
        // Same data flow as ChatInterface.tsx - all tier fields required
        // for consistent badge display in Saved/Kanban view.
        // ============================================================
        const saveData = {
          company_data: {
            name: company.name,
            // Story 5: industry may be absent in runtime response.
            industry: deriveIndustryDisplay(company.industry, company.categories),
            location: company.location,
            location_data: company.location_data || [],
            categories: company.categories || [],
            description: company.description,
            website: company.website,
            open_job_count: company.open_job_count,
            salary_range: company.salary_range,
            match_reasons: company.match_reasons,
            positioning_advice: company.positioning_advice,
            match_quality: company.match_quality,
            tier:
              company.tier ??
              (company.match_quality === 'role_match'
                ? 'A'
                : company.match_quality === 'skills_match'
                  ? 'B'
                  : undefined),
            tier_reason: company.tier_reason,
            is_verified: company.is_verified,
            has_matching_jobs: company.has_matching_jobs,
            matching_job_count: company.matching_job_count,
            matching_jobs: company.matching_jobs || [],
            has_open_jobs: company.has_open_jobs,
            // Career Intelligence - badge counts ("X role/skill matches")
            role_match_job_count: company.role_match_job_count,
            skills_match_job_count: company.skills_match_job_count,
            source: company.source,
            origin: company.origin || 'matches',
          },
          chat_id: 'browse',
          search_context: {
            query: 'Curated matches',
            intent: 'browse_companies',
            origin: 'matches',
            filters: {}
          },
          status: 'interested',
          source: 'db',
          company_id: company.company_id || company.id
        };

        const response = await fetch(`${API_URL}/api/companies/save`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${accessToken}`
          },
          body: JSON.stringify(saveData)
        });

        if (response.ok) {
          const result = await response.json();
          if (result.action === 'updated') {
            // Company was already saved - just sync state
            await fetchSavedCompanies();
            toast.info('Already saved', `${company.name} is already in your Saved list.`);
            trackEvent('company_saved', { already_saved: true, source: 'discover' });
          } else {
            // New save
            setSavedCompanyIds(prev => [...prev, companyId]);
            toast.success('Company saved', `${company.name} added to your list`);
            trackEvent('company_saved', { already_saved: false, source: 'discover' });
          }
        } else {
          // Simple error handling
          debugError('Failed to save company:', await response.text());
          toast.error('Save failed', 'Could not save company. Please try again.');
        }
      }
    } catch (error) {
      debugError('Error saving/unsaving company:', error);
      toast.error('Error', 'An unexpected error occurred. Please try again.');
    }
  };

  // Fetch curated companies from Supabase with enrichment
  // Uses best_match sort and limit=8 for curated inbox feel
  const fetchCompanies = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const url = `${API_URL}/api/companies/browse?limit=8&sort=best_match`;

      const response = await fetch(url, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...(session?.access_token && { 'Authorization': `Bearer ${session.access_token}` })
        }
      });

      if (response.ok) {
        const data = await response.json();
        // Backend provides enriched data for authenticated users:
        // - match_reasons: Why user fits this company
        // - positioning_advice: How to position yourself
        // - career_intelligence: Skill gaps, career paths
        setCompanies(data.companies || []);
      } else {
        setError('Companies browse feature coming soon');
        setCompanies([]);
      }
    } catch (err) {
      debugError('Error fetching companies:', err);
      setError('Unable to load companies');
      setCompanies([]);
    } finally {
      setLoading(false);
    }
  }, [session?.access_token]);

  // Fetch companies when modal opens (for authenticated users)
  // No viewMode check needed - go directly to companies
  useEffect(() => {
    if (isOpen && session?.access_token) {
      fetchCompanies();
    }
  }, [isOpen, session?.access_token, fetchCompanies]);

  // Reset state when modal closes
  useEffect(() => {
    if (!isOpen) {
      setCompanies([]);
      setError(null);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const wrapperClass = embedInPage
    ? 'flex-1 flex flex-col min-h-0 overflow-hidden'
    : 'fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn';

  const pageBg = embedInPage ? { backgroundColor: 'var(--landing-bg)' } : undefined;

  return (
    <div className={wrapperClass} style={pageBg}>
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          <Target className="w-5 h-5" strokeWidth={1.5} />
        </div>
        <div className="section-header-text">
          <h1 className="section-header-title">Matches</h1>
          <p className="section-header-subtitle">Companies that match your profile and goals.</p>
        </div>
        {!embedInPage && (
          <button type="button" onClick={onClose} aria-label="Close" className="section-header-close">
            <X className="w-5 h-5" />
          </button>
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
          <div className="h-full flex items-center justify-center p-6 md:p-12" style={{ backgroundColor: 'var(--landing-bg)' }}>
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
          <div className="h-full flex flex-col" style={{ backgroundColor: 'var(--landing-bg)' }}>
            {/* Companies Grid — horizontal inset matches Shortlist (SavedCompaniesKanban); full width, no max-w so cards align with pipeline pages */}
            <div className="flex-1 overflow-y-auto px-16 md:px-12 py-5">
              <div className="w-full min-w-0">
                {/* Loading State with Skeleton */}
                {loading && (
                  <div className="space-y-8 animate-fade-in">
                    <div className="flex flex-col items-center justify-center pt-8 pb-4">
                      {/* New Minimal Circular Loader (iOS Style) */}
                      <div className="relative mb-8 flex justify-center">
                        <Spinner size="xl" className="text-[var(--color-accent)]" />
                      </div>
                      
                      <div className="text-center space-y-3 max-w-xs mx-auto">
                        <h3 className="text-sm font-bold text-gray-900 uppercase tracking-widest" style={{ fontFamily: 'var(--font-family-card)' }}>
                          Personalizing matches
                        </h3>
                        
                        {/* Progress Bar Container */}
                        <div className="w-full bg-gray-100 h-1 rounded-full overflow-hidden relative">
                          <div 
                            className="absolute top-0 left-0 h-full bg-[var(--color-accent)] transition-all duration-700 ease-out rounded-full"
                            style={{ width: `${((loadingStep + 1) / LOADING_STEPS.length) * 100}%` }}
                          />
                        </div>

                        <p className="text-[13px] text-[var(--color-accent)] font-semibold animate-pulse" style={{ fontFamily: 'var(--font-family-card)' }}>
                          {LOADING_STEPS[loadingStep]}
                        </p>
                        <p className="text-[11px] text-gray-400 font-medium italic mt-1 leading-relaxed" style={{ fontFamily: 'var(--font-family-card)' }}>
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
                {error && !loading && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 mx-auto mb-4 opacity-40" style={{ color: 'var(--color-text-muted)' }} />
                    <p style={{ color: 'var(--color-text-muted)' }}>{error}</p>
                  </div>
                )}

                {/* Empty State */}
                {!loading && !error && companies.length === 0 && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 mx-auto mb-4 opacity-40" style={{ color: 'var(--color-text-muted)' }} />
                    <p style={{ color: 'var(--color-text-muted)' }}>No companies found</p>
                  </div>
                )}

                {/* Companies Grid with OpportunityCard - prominent match reasons */}
                {!loading && companies.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-stretch">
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
                {!loading && companies.length > 0 && (
                  <div className="mt-8 flex justify-center">
                    <div 
                      className="inline-flex items-center gap-2.5 px-4 py-2 rounded-full border bg-gray-50/50 shadow-sm transition-all hover:bg-gray-50"
                      style={{ 
                        borderColor: 'var(--color-border-light)',
                        fontFamily: 'var(--font-family-card)'
                      }}
                    >
                      <span className="text-sm font-semibold text-gray-700">
                        {companies.length} Matches Found
                      </span>
                      <div className="w-px h-3 bg-gray-200"></div>
                      <div className="flex items-center gap-1.5 text-[var(--color-accent)] font-bold text-xs uppercase tracking-tight">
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
