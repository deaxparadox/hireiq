// frontend/components/settings/DiscoverModal.tsx
// Full-screen discover modal - shows matching companies directly

"use client";

import React, { useState, useEffect, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { X, Building2, Loader2, ArrowLeft } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { debugLog, debugError } from '../../lib/debugLog';
import OpportunityCard from '../opportunities/OpportunityCard';
import OpportunityCardSkeleton from '../opportunities/OpportunityCardSkeleton';
import MatchesEmptyState from '../ui/MatchesEmptyState';
import MatchesOnboarding from '../ui/MatchesOnboarding';
import SignupNudgeModal from '../ui/SignupNudgeModal';
import { NudgeReason, NUDGE_REASONS } from '../../constants/nudgeReasons';
import { requireAuth } from '../../lib/authGuard';
import { API_URL } from '@/lib/config';
import { trackEvent } from '@/lib/analytics';
import type { Company } from '../../types';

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

const DiscoverModal: React.FC<DiscoverModalProps> = ({ isOpen, onClose, onNewChat, onNavigateToAuth, embedInPage, backRoute }) => {
  const router = useRouter();
  // State for companies view (no viewMode needed - always show companies directly)
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedCompanyIds, setSavedCompanyIds] = useState<string[]>([]);
  // Server-driven feature flags from browse API response
  const [showGraphEnrich, setShowGraphEnrich] = useState<boolean | undefined>(undefined);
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
        const ids = (data.saved_companies || []).map((c: any) =>
          c.company_id || c.id || c.company_name || c.name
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
            industry: company.industry,
            location: company.location,
            company_type: company.company_type,
            size: company.size,
            description: company.description,
            website: company.website,
            match_reasons: company.match_reasons,
            positioning_advice: company.positioning_advice,
            // Tier fields - badge color and label
            tier: company.tier,                         // 'A', 'B', or 'C'
            tier_reason: company.tier_reason,           // Tooltip text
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
      const url = `${API_URL}/api/companies/browse?limit=8&enrich=true&sort=best_match`;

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
        // - features.show_graph_enrich: Enable graph ranking UI (Week 1)
        setCompanies(data.companies || []);
        // Store server-driven feature flags for UI rendering
        setShowGraphEnrich(data.features?.show_graph_enrich);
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
    ? 'flex-1 flex flex-col min-h-0 bg-[var(--color-card)]'
    : 'fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn';

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  return (
    <div className={wrapperClass}>
      <div className="px-6 py-4 border-b shrink-0" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
        <div className="flex items-center gap-4">
          {embedInPage && (
            <button
              onClick={handleBack}
              aria-label="Back"
              className="p-2 rounded-lg transition-colors hover:bg-[var(--color-border-light)]"
              style={{ color: 'var(--color-text-muted)' }}
            >
              <ArrowLeft className="w-5 h-5" />
            </button>
          )}
          <div className="flex-1">
            <h2 className="text-xl font-semibold" style={{ fontFamily: 'var(--font-family-serif)', color: 'var(--color-text-primary)' }}>Matches</h2>
            <p className="text-sm mt-0.5" style={{ color: 'var(--color-text-muted)' }}>Companies that match your profile and goals.</p>
          </div>
          {!embedInPage && (
            <button
              onClick={onClose}
              aria-label="Close"
              className="p-2 rounded-lg transition-colors hover:bg-[var(--color-border-light)]"
              style={{ color: 'var(--color-text-muted)' }}
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>
      </div>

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
          <div className="h-full flex items-center justify-center p-8" style={{ backgroundColor: 'var(--color-background)' }}>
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
          <div className="h-full flex flex-col" style={{ backgroundColor: 'var(--color-background)' }}>
            {/* Companies Grid */}
            <div className="flex-1 overflow-y-auto px-6 py-5">
              <div className="max-w-5xl mx-auto">
                {/* Onboarding Banner - shows for first-time users */}
                <MatchesOnboarding
                  onExplore={() => {
                    onClose();
                    onNewChat();
                  }}
                />

                {/* Loading State with Skeleton */}
                {loading && (
                  <div className="space-y-4">
                    <div className="text-center text-sm mb-4 flex items-center justify-center gap-2" style={{ color: 'var(--color-text-muted)' }}>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Personalizing matches...
                    </div>
                    {/* Skeleton grid - 8 skeletons for curated feel */}
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 items-start">
                      {Array.from({ length: 8 }).map((_, i) => (
                        <OpportunityCardSkeleton key={i} />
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
                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 items-start">
                    {companies.map((company, index) => {
                      const companyId = company.company_id || company.id || company.name;
                      return (
                        <OpportunityCard
                          key={company.id || company.company_id || `${company.name}-${index}`}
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
                          showGraphEnrich={showGraphEnrich}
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

                {/* Results count */}
                {!loading && companies.length > 0 && (
                  <div className="mt-6 text-center text-sm" style={{ color: 'var(--color-text-muted)' }}>
                    Showing {companies.length} matches
                    <span className="ml-1" style={{ color: 'var(--color-text-primary)' }}>· Personalized for you</span>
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
