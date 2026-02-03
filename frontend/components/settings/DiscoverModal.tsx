// frontend/components/settings/DiscoverModal.tsx
// Full-screen discover modal with Mercor-inspired design

"use client";

import React, { useState, useEffect, useCallback } from 'react';
import {
  X, Building2, Users, Calendar, MapPin, Globe, ArrowLeft, Loader2,
  Search, Zap, TrendingUp, Clock, ChevronDown, SlidersHorizontal,
  Code, Briefcase, Landmark, BarChart3, DollarSign, Cpu, Palette,
  Languages, GraduationCap, Layers, Trash2, Star, Home, Wifi
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import OpportunityCard from '../opportunities/OpportunityCard';
import OpportunityCardSkeleton from '../opportunities/OpportunityCardSkeleton';
import MatchesEmptyState from '../ui/MatchesEmptyState';
import SignupNudgeModal from '../ui/SignupNudgeModal';
import { NudgeReason, NUDGE_REASONS } from '../../constants/nudgeReasons';
import { requireAuth } from '../../lib/authGuard';
import type { Company } from '../../types';

interface DiscoverModalProps {
  isOpen: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onOpenCompanies: () => void;
  onNavigateToAuth?: () => void;
}

type ViewMode = 'lists' | 'companies';
type SortMode = 'best_match' | 'trending' | 'newest';

// Industry filter options with icons
const INDUSTRY_FILTERS = [
  { id: 'technology', label: 'Technology', icon: Code },
  { id: 'finance', label: 'Finance', icon: DollarSign },
  { id: 'healthcare', label: 'Healthcare', icon: Briefcase },
  { id: 'consulting', label: 'Consulting', icon: BarChart3 },
  { id: 'government', label: 'Government', icon: Landmark },
  { id: 'manufacturing', label: 'Manufacturing', icon: Cpu },
  { id: 'design', label: 'Design', icon: Palette },
  { id: 'education', label: 'Education', icon: GraduationCap },
  { id: 'media', label: 'Media & Entertainment', icon: Languages },
  { id: 'other', label: 'Other', icon: Layers },
];

const DiscoverModal: React.FC<DiscoverModalProps> = ({ isOpen, onClose, onNewChat, onNavigateToAuth }) => {
  const [viewMode, setViewMode] = useState<ViewMode>('lists');
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [sortMode, setSortMode] = useState<SortMode>('best_match');
  const [selectedIndustry, setSelectedIndustry] = useState<string | null>(null);
  const [showFilterMenu, setShowFilterMenu] = useState(false);
  const [showIndustryDropdown, setShowIndustryDropdown] = useState(false);
  const [industryFilterActive, setIndustryFilterActive] = useState(false);
  const [savedCompanyIds, setSavedCompanyIds] = useState<string[]>([]);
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
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/companies/saved`, {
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
        console.log('📋 Loaded saved companies:', ids.length);
      }
    } catch (error) {
      console.error('Error fetching saved companies:', error);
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
        const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/companies/saved/remove`, {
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
          console.log('❌ Unsaved company:', company.name);
          toast.info('Company removed', `${company.name} removed from your list`);
        } else {
          const errorText = await response.text();
          console.error('Failed to unsave company:', errorText);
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
            query: searchQuery || selectedIndustry || 'Browse companies',
            intent: 'browse_companies',
            origin: 'matches',
            filters: { industry: selectedIndustry, sort: sortMode }
          },
          status: 'interested',
          source: 'db',
          company_id: company.company_id || company.id
        };

        const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/companies/save`, {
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
          } else {
            // New save
            setSavedCompanyIds(prev => [...prev, companyId]);
            toast.success('Company saved', `${company.name} added to your list`);
          }
        } else {
          // Simple error handling
          console.error('Failed to save company:', await response.text());
          toast.error('Save failed', 'Could not save company. Please try again.');
        }
      }
    } catch (error) {
      console.error('Error saving/unsaving company:', error);
      toast.error('Error', 'An unexpected error occurred. Please try again.');
    }
  };

  // Fetch companies from Supabase with enrichment
  // Wrapped in useCallback to ensure stable reference for useEffect dependencies
  const fetchCompanies = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      let url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/companies/browse?limit=10&enrich=true`;
      if (sortMode) url += `&sort=${sortMode}`;
      if (selectedIndustry) url += `&industry=${selectedIndustry}`;
      if (searchQuery) url += `&search=${encodeURIComponent(searchQuery)}`;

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
      console.error('Error fetching companies:', err);
      setError('Unable to load companies');
      setCompanies([]);
    } finally {
      setLoading(false);
    }
  }, [sortMode, selectedIndustry, searchQuery, session?.access_token]);

  // Fetch companies when switching to companies view or when auth becomes available
  // fetchCompanies is memoized with useCallback, so it only changes when its deps change
  useEffect(() => {
    if (viewMode === 'companies' && isOpen && session?.access_token) {
      fetchCompanies();
    }
  }, [viewMode, isOpen, session?.access_token, fetchCompanies]);

  // Debounced search - separate effect to avoid immediate fetch on every keystroke
  // All condition variables must be in deps to satisfy React's rules of hooks
  useEffect(() => {
    if (viewMode === 'companies' && isOpen && searchQuery !== undefined && session?.access_token) {
      const timer = setTimeout(() => {
        fetchCompanies();
      }, 300);
      return () => clearTimeout(timer);
    }
  }, [viewMode, isOpen, searchQuery, session?.access_token, fetchCompanies]);

  // Reset view when modal closes
  useEffect(() => {
    if (!isOpen) {
      setViewMode('lists');
      setCompanies([]);
      setError(null);
      setSearchQuery('');
      setSortMode('best_match');
      setSelectedIndustry(null);
      setShowFilterMenu(false);
      setShowIndustryDropdown(false);
      setIndustryFilterActive(false);
    }
  }, [isOpen]);

  const handleOpenCompanies = () => {
    setViewMode('companies');
  };

  const handleBackToLists = () => {
    setViewMode('lists');
  };

  const clearFilters = () => {
    setSelectedIndustry(null);
    setSearchQuery('');
    setShowFilterMenu(false);
    setShowIndustryDropdown(false);
    setIndustryFilterActive(false);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col">
      {/* Header */}
      <div className="px-6 py-4 border-b border-gray-200 bg-white">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            {viewMode === 'companies' && (
              <button
                onClick={handleBackToLists}
                className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
              >
                <ArrowLeft className="w-5 h-5 text-gray-500" />
              </button>
            )}
            <h2 className="text-2xl font-bold text-gray-900">
              {viewMode === 'lists' ? 'Matches' : 'Best Matches'}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X className="w-6 h-6 text-gray-400 hover:text-gray-600" />
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 overflow-hidden">
        {/* Lists View */}
        {viewMode === 'lists' && (
          <div className="flex h-full">
            {/* Left Sidebar */}
            <div className="w-72 flex-shrink-0 p-8 border-r border-gray-200 bg-white">
              <p className="text-sm text-gray-500 leading-relaxed">
                Curated opportunities matched to your profile, skills, and career goals.
              </p>
            </div>

            {/* Right Content Area */}
            <div className="flex-1 overflow-y-auto p-8 bg-gray-50">
              <div className="max-w-3xl">
                {/* Empty State for Non-Authenticated Users */}
                {/* Shows ghost cards and prompts to sign up or explore */}
                {!session?.access_token && (
                  <div className="mb-8">
                    <MatchesEmptyState
                      onSignUp={() => onNavigateToAuth?.()}
                      onExplore={onNewChat}
                    />
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Companies Card */}
                  <button
                    onClick={handleOpenCompanies}
                    className="p-6 rounded-xl border border-gray-200 bg-white hover:border-indigo-300 hover:shadow-md transition-all text-left group"
                  >
                    <div className="w-12 h-12 rounded-xl bg-indigo-100 flex items-center justify-center mb-4 group-hover:bg-indigo-200 transition-colors">
                      <Building2 className="w-6 h-6 text-indigo-600" />
                    </div>
                    <h4 className="font-semibold text-gray-900 mb-1">Companies</h4>
                    <p className="text-sm text-gray-500 mb-3">
                      Browse and discover companies from our database.
                    </p>
                    <span className="text-sm font-medium text-indigo-600">Browse Companies →</span>
                  </button>

                  {/* Recruiters Card */}
                  <div className="p-6 rounded-xl border border-gray-200 bg-white/50 text-left opacity-60">
                    <div className="w-12 h-12 rounded-xl bg-gray-100 flex items-center justify-center mb-4">
                      <Users className="w-6 h-6 text-gray-400" />
                    </div>
                    <div className="flex items-center gap-2 mb-1">
                      <h4 className="font-semibold text-gray-900">Recruiters</h4>
                      <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded-full">Coming Soon</span>
                    </div>
                    <p className="text-sm text-gray-500">
                      Save and manage recruiter contacts for your job search.
                    </p>
                  </div>

                  {/* Events Card */}
                  <div className="p-6 rounded-xl border border-gray-200 bg-white/50 text-left opacity-60">
                    <div className="w-12 h-12 rounded-xl bg-gray-100 flex items-center justify-center mb-4">
                      <Calendar className="w-6 h-6 text-gray-400" />
                    </div>
                    <div className="flex items-center gap-2 mb-1">
                      <h4 className="font-semibold text-gray-900">Events</h4>
                      <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded-full">Coming Soon</span>
                    </div>
                    <p className="text-sm text-gray-500">
                      Track career fairs, networking events, and interview schedules.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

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

        {/* Companies View - Mercor-inspired */}
        {viewMode === 'companies' && (
          <div className="h-full flex flex-col bg-gray-50">
            {/* Search and Filter Bar */}
            <div className="px-8 py-5 bg-white border-b border-gray-200">
              <div className="max-w-5xl mx-auto">
                {/* Search Row - Mercor style */}
                <div className="flex items-center gap-3 relative">
                  {/* Filter Icon */}
                  <button
                    onClick={() => {
                      setShowFilterMenu(!showFilterMenu);
                      setShowIndustryDropdown(false);
                    }}
                    className={`p-2.5 rounded-lg border transition-colors ${
                      showFilterMenu || industryFilterActive
                        ? 'bg-violet-50 border-violet-200'
                        : 'border-gray-200 hover:bg-gray-50'
                    }`}
                  >
                    <SlidersHorizontal className={`w-5 h-5 ${showFilterMenu || industryFilterActive ? 'text-violet-600' : 'text-gray-400'}`} />
                  </button>

                  {/* Search Input */}
                  <div className="flex-1 relative">
                    <Search className="absolute left-4 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
                    <input
                      type="text"
                      placeholder="Type to search"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      className="w-full pl-12 pr-4 py-2.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent text-gray-900 placeholder-gray-400"
                    />
                  </div>

                  {/* Filter Menu Dropdown (appears when clicking filter icon) */}
                  {showFilterMenu && (
                    <div className="absolute top-full left-0 mt-2 w-64 bg-white rounded-xl border border-gray-200 shadow-lg z-50">
                      <div className="py-2">
                        <button
                          onClick={() => {
                            setShowFilterMenu(false);
                            setIndustryFilterActive(true);
                            setShowIndustryDropdown(true);
                          }}
                          className="w-full flex items-center gap-3 px-4 py-2.5 text-left hover:bg-gray-50 transition-colors text-gray-700"
                        >
                          <Layers className="w-5 h-5 text-gray-400" />
                          <span className="text-sm">Industry</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                {/* Active Filters Row - Only shows when filter is active */}
                {industryFilterActive && (
                  <div className="flex items-center gap-2 mt-4 relative">
                    {/* Industry Filter Chip */}
                    <button
                      onClick={() => setShowIndustryDropdown(!showIndustryDropdown)}
                      className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm border transition-colors ${
                        selectedIndustry
                          ? 'bg-violet-50 border-violet-200 text-violet-700'
                          : 'border-violet-200 text-violet-600 bg-violet-50'
                      }`}
                    >
                      <Layers className="w-4 h-4" />
                      {selectedIndustry
                        ? INDUSTRY_FILTERS.find(f => f.id === selectedIndustry)?.label || 'Industry'
                        : 'Industry'
                      }
                    </button>

                    {/* Clear Button */}
                    <button
                      onClick={clearFilters}
                      className="flex items-center gap-1 px-3 py-1.5 text-sm text-gray-500 hover:text-gray-700 transition-colors"
                    >
                      <X className="w-3 h-3" />
                      Clear
                    </button>

                    {/* Industry Dropdown */}
                    {showIndustryDropdown && (
                      <div className="absolute top-full left-0 mt-2 w-72 bg-white rounded-xl border border-gray-200 shadow-lg z-50">
                        <div className="p-3 border-b border-gray-100 flex items-center justify-between">
                          <span className="font-medium text-gray-900">Industry</span>
                          <button
                            onClick={() => {
                              setSelectedIndustry(null);
                              setShowIndustryDropdown(false);
                            }}
                            className="p-1 hover:bg-gray-100 rounded transition-colors"
                          >
                            <Trash2 className="w-4 h-4 text-red-400" />
                          </button>
                        </div>
                        <div className="py-2 max-h-80 overflow-y-auto">
                          {INDUSTRY_FILTERS.map((filter) => {
                            const Icon = filter.icon;
                            return (
                              <button
                                key={filter.id}
                                onClick={() => {
                                  setSelectedIndustry(filter.id);
                                  setShowIndustryDropdown(false);
                                }}
                                className={`w-full flex items-center gap-3 px-4 py-2.5 text-left hover:bg-gray-50 transition-colors ${
                                  selectedIndustry === filter.id ? 'bg-violet-50 text-violet-700' : 'text-gray-700'
                                }`}
                              >
                                <Icon className="w-5 h-5 text-gray-400" />
                                <span className="text-sm">{filter.label}</span>
                                {selectedIndustry === filter.id && (
                                  <span className="ml-auto text-violet-600">✓</span>
                                )}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Companies Grid */}
            <div className="flex-1 overflow-y-auto px-8 py-6">
              <div className="max-w-5xl mx-auto">
                {/* Loading State with Skeleton */}
                {loading && (
                  <div className="space-y-4">
                    {/* Enrichment loading message for authenticated users */}
                    {session?.access_token && (
                      <div className="text-center text-sm text-gray-500 mb-4 flex items-center justify-center gap-2">
                        <Loader2 className="w-4 h-4 animate-spin" />
                        Personalizing matches based on your profile...
                      </div>
                    )}
                    {/* Skeleton grid */}
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                      {Array.from({ length: 10 }).map((_, i) => (
                        <OpportunityCardSkeleton key={i} />
                      ))}
                    </div>
                  </div>
                )}

                {/* Error State */}
                {error && !loading && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                    <p className="text-gray-500">{error}</p>
                  </div>
                )}

                {/* Empty State */}
                {!loading && !error && companies.length === 0 && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                    <p className="text-gray-500">No companies found</p>
                  </div>
                )}

                {/* Companies Grid with OpportunityCard */}
                {!loading && companies.length > 0 && (
                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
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
                          onSave={session?.access_token ? handleSaveCompany : undefined}
                          isSaved={savedCompanyIds.includes(companyId)}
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
                  <div className="mt-6 text-center text-sm text-gray-400">
                    Showing {companies.length} companies
                    {session?.access_token && (
                      <span className="ml-1 text-indigo-500">• Personalized for you</span>
                    )}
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
