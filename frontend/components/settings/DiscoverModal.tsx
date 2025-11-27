// frontend/components/settings/DiscoverModal.tsx
// Full-screen discover modal for Lists (Companies, Recruiters, Events)

"use client";

import React, { useState, useEffect } from 'react';
import { X, Building2, Users, Calendar, MapPin, Globe, ArrowLeft, Loader2 } from 'lucide-react';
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
}

type ViewMode = 'lists' | 'companies';

const DiscoverModal: React.FC<DiscoverModalProps> = ({ isOpen, onClose }) => {
  const [viewMode, setViewMode] = useState<ViewMode>('lists');
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { session } = useAuth();

  // Fetch companies from Supabase
  const fetchCompanies = async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/companies/browse?limit=15`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...(session?.access_token && { 'Authorization': `Bearer ${session.access_token}` })
        }
      });

      if (response.ok) {
        const data = await response.json();
        setCompanies(data.companies || []);
      } else {
        // If endpoint doesn't exist, show placeholder message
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

  // Fetch companies when switching to companies view
  useEffect(() => {
    if (viewMode === 'companies' && isOpen) {
      fetchCompanies();
    }
  }, [viewMode, isOpen]);

  // Reset view when modal closes
  useEffect(() => {
    if (!isOpen) {
      setViewMode('lists');
      setCompanies([]);
      setError(null);
    }
  }, [isOpen]);

  const handleOpenCompanies = () => {
    setViewMode('companies');
  };

  const handleBackToLists = () => {
    setViewMode('lists');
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
              {viewMode === 'lists' ? 'Lists' : 'Companies'}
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
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar */}
        <div className="w-72 flex-shrink-0 p-8 border-r border-gray-200 bg-white">
          {viewMode === 'lists' ? (
            <>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Your Lists</h3>
              <p className="text-sm text-gray-500 leading-relaxed mb-6">
                Organize and track your job search with curated lists of companies, recruiters, and events.
              </p>

              <div className="space-y-2">
                <button
                  onClick={handleOpenCompanies}
                  className="w-full flex items-center gap-3 px-4 py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors"
                >
                  <Building2 className="w-4 h-4" />
                  Browse Companies
                </button>
              </div>
            </>
          ) : (
            <>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Browse Companies</h3>
              <p className="text-sm text-gray-500 leading-relaxed mb-6">
                Explore companies from our database. Click on any company to learn more.
              </p>
              <div className="text-sm text-gray-400">
                {companies.length > 0 && `Showing ${companies.length} companies`}
              </div>
            </>
          )}
        </div>

        {/* Right Content Area */}
        <div className="flex-1 overflow-y-auto p-8 bg-gray-50">
          <div className="max-w-3xl">
            {/* Lists View */}
            {viewMode === 'lists' && (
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
            )}

            {/* Companies View */}
            {viewMode === 'companies' && (
              <div className="space-y-4">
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
                  <div className="grid grid-cols-1 gap-4">
                    {companies.map((company) => (
                      <div
                        key={company.id}
                        className="p-5 rounded-xl border border-gray-200 bg-white hover:border-gray-300 hover:shadow-sm transition-all"
                      >
                        <div className="flex items-start gap-4">
                          <div className="w-12 h-12 rounded-xl bg-indigo-100 flex items-center justify-center flex-shrink-0">
                            <Building2 className="w-6 h-6 text-indigo-600" />
                          </div>
                          <div className="flex-1 min-w-0">
                            <h4 className="font-semibold text-gray-900 mb-1">{company.name}</h4>

                            <div className="flex flex-wrap items-center gap-3 text-sm text-gray-500 mb-2">
                              {company.industry && (
                                <span className="px-2 py-0.5 bg-gray-100 rounded-full text-xs">
                                  {company.industry}
                                </span>
                              )}
                              {company.location && (
                                <span className="flex items-center gap-1">
                                  <MapPin className="w-3 h-3" />
                                  {company.location}
                                </span>
                              )}
                              {company.size && (
                                <span className="text-xs text-gray-400">
                                  {company.size}
                                </span>
                              )}
                            </div>

                            {company.description && (
                              <p className="text-sm text-gray-600 line-clamp-2">
                                {company.description}
                              </p>
                            )}

                            {company.website && (
                              <a
                                href={company.website.startsWith('http') ? company.website : `https://${company.website}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:text-indigo-700 mt-2"
                              >
                                <Globe className="w-3 h-3" />
                                Website
                              </a>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default DiscoverModal;
