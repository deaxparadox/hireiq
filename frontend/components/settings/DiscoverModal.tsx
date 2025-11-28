// frontend/components/settings/DiscoverModal.tsx
// Full-screen discover modal with Mercor-inspired design

"use client";

import React, { useState, useEffect } from 'react';
import {
  X, Building2, Users, Calendar, MapPin, Globe, ArrowLeft, Loader2,
  Search, Zap, TrendingUp, Clock, ChevronDown, SlidersHorizontal,
  Code, Briefcase, Landmark, BarChart3, DollarSign, Cpu, Palette,
  Languages, GraduationCap, Layers, Trash2, Star, Home, Wifi
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

interface DiscoverModalProps {
  isOpen: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onOpenCompanies: () => void;
}

interface Company {
  id: string;
  name: string;
  industry?: string;
  location?: string;
  description?: string;
  website?: string;
  size?: string;
  company_type?: string;
  founded?: number;
  is_trending?: boolean;
  is_new?: boolean;
  // Rich data fields
  tech_stack?: string[];
  perks?: string[];
  funding_type?: string;
  salary_summary?: string;
  work_env_type?: string;
  active_job_count?: number;
  review_scores?: {
    glassdoor?: number;
    blind?: number;
    builtin?: number;
  };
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

const DiscoverModal: React.FC<DiscoverModalProps> = ({ isOpen, onClose }) => {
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
  const { session } = useAuth();

  // Fetch companies from Supabase
  const fetchCompanies = async () => {
    setLoading(true);
    setError(null);

    try {
      let url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/companies/browse?limit=20`;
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
        // Backend now provides is_trending and is_new flags based on sort mode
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
  };

  // Fetch companies when switching to companies view or filters change
  useEffect(() => {
    if (viewMode === 'companies' && isOpen) {
      fetchCompanies();
    }
  }, [viewMode, isOpen, sortMode, selectedIndustry]);

  // Debounced search
  useEffect(() => {
    if (viewMode === 'companies' && isOpen && searchQuery !== undefined) {
      const timer = setTimeout(() => {
        fetchCompanies();
      }, 300);
      return () => clearTimeout(timer);
    }
  }, [searchQuery]);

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
              {viewMode === 'lists' ? 'Lists' : 'Explore companies'}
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
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Your Lists</h3>
              <p className="text-sm text-gray-500 leading-relaxed">
                Discover new companies, recruiters and events for landing at the place you fit.
              </p>
            </div>

            {/* Right Content Area */}
            <div className="flex-1 overflow-y-auto p-8 bg-gray-50">
              <div className="max-w-3xl">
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

                  {/* Sort Tabs - with violet brand */}
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => setSortMode('best_match')}
                      className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all border ${
                        sortMode === 'best_match'
                          ? 'bg-violet-50 text-violet-600 border-violet-200'
                          : 'text-gray-500 border-transparent hover:bg-gray-50'
                      }`}
                    >
                      <Zap className="w-4 h-4" />
                      Best match
                    </button>
                    <button
                      onClick={() => setSortMode('trending')}
                      className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all border ${
                        sortMode === 'trending'
                          ? 'bg-violet-50 text-violet-600 border-violet-200'
                          : 'text-gray-500 border-transparent hover:bg-gray-50'
                      }`}
                    >
                      <TrendingUp className="w-4 h-4" />
                      Trending
                    </button>
                    <button
                      onClick={() => setSortMode('newest')}
                      className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all border ${
                        sortMode === 'newest'
                          ? 'bg-violet-50 text-violet-600 border-violet-200'
                          : 'text-gray-500 border-transparent hover:bg-gray-50'
                      }`}
                    >
                      <Clock className="w-4 h-4" />
                      Newest
                    </button>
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
                {loading && (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 className="w-8 h-8 text-indigo-600 animate-spin" />
                  </div>
                )}

                {error && !loading && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                    <p className="text-gray-500">{error}</p>
                  </div>
                )}

                {!loading && !error && companies.length === 0 && (
                  <div className="text-center py-12">
                    <Building2 className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                    <p className="text-gray-500">No companies found</p>
                  </div>
                )}

                {!loading && companies.length > 0 && (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                    {companies.map((company) => (
                      <div
                        key={company.id}
                        className="p-5 rounded-xl border border-gray-200 bg-white hover:border-gray-300 hover:shadow-md transition-all cursor-pointer group"
                      >
                        {/* Company Name & Badge */}
                        <div className="mb-3">
                          <div className="flex items-start justify-between gap-2">
                            <h4 className="font-semibold text-gray-900 group-hover:text-indigo-600 transition-colors line-clamp-1">
                              {company.name}
                            </h4>
                            {company.is_trending && (
                              <span className="flex-shrink-0 px-2 py-0.5 bg-orange-100 text-orange-600 text-xs font-medium rounded-full">
                                Trending
                              </span>
                            )}
                            {company.is_new && !company.is_trending && (
                              <span className="flex-shrink-0 px-2 py-0.5 bg-green-100 text-green-600 text-xs font-medium rounded-full">
                                New
                              </span>
                            )}
                          </div>

                          {/* Industry & Company Type Tags */}
                          <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                            {company.industry && (
                              <span className="px-2 py-0.5 bg-gray-100 text-gray-600 text-xs rounded-full">
                                {company.industry}
                              </span>
                            )}
                            {company.company_type && (
                              <span className={`px-2 py-0.5 text-xs rounded-full ${
                                company.company_type.toLowerCase().includes('startup')
                                  ? 'bg-violet-100 text-violet-700'
                                  : company.company_type.toLowerCase().includes('enterprise') || company.company_type.toLowerCase().includes('public')
                                  ? 'bg-blue-100 text-blue-700'
                                  : 'bg-indigo-100 text-indigo-700'
                              }`}>
                                {company.company_type}
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Description - compact */}
                        {company.description && (
                          <p className="text-sm text-gray-500 line-clamp-2 mb-3 min-h-[40px]">
                            {company.description}
                          </p>
                        )}

                        {/* Rich Info Badges */}
                        <div className="flex flex-wrap gap-1.5 mb-3">
                          {company.work_env_type && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-emerald-50 text-emerald-700 text-xs rounded-full">
                              {company.work_env_type === 'remote' ? <Wifi className="w-3 h-3" /> : <Home className="w-3 h-3" />}
                              {company.work_env_type}
                            </span>
                          )}
                          {company.salary_summary && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-green-50 text-green-700 text-xs rounded-full">
                              <DollarSign className="w-3 h-3" />
                              {company.salary_summary}
                            </span>
                          )}
                          {company.active_job_count && company.active_job_count > 0 && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-blue-50 text-blue-700 text-xs rounded-full">
                              <Briefcase className="w-3 h-3" />
                              {company.active_job_count} open
                            </span>
                          )}
                          {company.review_scores?.glassdoor && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-yellow-50 text-yellow-700 text-xs rounded-full">
                              <Star className="w-3 h-3" />
                              {company.review_scores.glassdoor}
                            </span>
                          )}
                        </div>

                        {/* Tech Stack - shown if available */}
                        {company.tech_stack && company.tech_stack.length > 0 && (
                          <div className="flex flex-wrap gap-1 mb-3">
                            {company.tech_stack.slice(0, 4).map((tech, idx) => (
                              <span key={idx} className="px-1.5 py-0.5 bg-gray-50 text-gray-600 text-[10px] rounded border border-gray-200">
                                {tech}
                              </span>
                            ))}
                            {company.tech_stack.length > 4 && (
                              <span className="px-1.5 py-0.5 text-gray-400 text-[10px]">
                                +{company.tech_stack.length - 4}
                              </span>
                            )}
                          </div>
                        )}

                        {/* Bottom Row - Location & Website */}
                        <div className="flex items-center justify-between pt-3 border-t border-gray-100">
                          <div className="flex items-center gap-3 text-xs text-gray-400">
                            {company.location && (
                              <span className="flex items-center gap-1">
                                <MapPin className="w-3 h-3" />
                                <span className="truncate max-w-[100px]">{company.location}</span>
                              </span>
                            )}
                            {company.size && (
                              <span className="flex items-center gap-1">
                                <Users className="w-3 h-3" />
                                {company.size}
                              </span>
                            )}
                          </div>

                          {company.website && (
                            <a
                              href={company.website.startsWith('http') ? company.website : `https://${company.website}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              onClick={(e) => e.stopPropagation()}
                              className="text-xs text-indigo-600 hover:text-indigo-700 font-medium"
                            >
                              Visit →
                            </a>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Results count */}
                {!loading && companies.length > 0 && (
                  <div className="mt-6 text-center text-sm text-gray-400">
                    Showing {companies.length} companies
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
