// frontend/components/dashboard/SavedCompaniesKanban.tsx
// Parent component - GTM Pipeline with 2-panel layout: MY COMPANIES + CONNECT & ENGAGE

import React, { useState, useEffect } from 'react';
import { Building, Plus, Filter, Search, X } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { debugLog, debugError } from '../../lib/debugLog';
import { ConfirmModal } from '../ui/ConfirmModal';
import KanbanCompanyList from './KanbanCompanyList';
import KanbanNetworkingPanel from './KanbanNetworkingPanel';
import type { InlineJob } from './InlineJobCard';
import { EmailDraftPanel } from '../engage';
import type { Contact } from '../contacts';
import { API_URL } from '@/lib/config';

// Company status type for Phase 1 tracking (flow: interested → contacted → applied → ...)
type CompanyStatus = 'interested' | 'contacted' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'withdrawn' | 'accepted';

interface SavedCompany {
  id: string;
  company_id?: string;
  company_data: {
    id?: string;
    name: string;
    industry: string;
    location?: string;
    company_type?: string;
    size?: string;
    description?: string;
    website?: string;
    domain?: string;
    employee_count?: string;
    match_reasons?: string[];
    positioning_advice?: string[];
    relevance_score?: number;
    source?: string;
    // Tier fields
    tier?: 'A' | 'B' | 'C';
    is_verified?: boolean;
    has_matching_jobs?: boolean;
    matching_job_count?: number;
    has_open_jobs?: boolean;
    origin?: 'chat' | 'matches';
    is_startup?: boolean;
  };
  chat_id: string;
  search_context: {
    query: string;
    intent: string;
    origin?: 'chat' | 'matches';
    filters?: any;
  };
  status: CompanyStatus;
  previous_status?: CompanyStatus;
  source: 'db' | 'llm';
  saved_at: string;
  status_updated_at: string;
  // Phase 1 Tracking fields
  contacted_at?: string;  // When user reached out to someone at this company
  applied_at?: string;
  application_source?: 'linkedin' | 'company_site' | 'referral' | 'indeed' | 'email' | 'other';
  external_job_url?: string;
  application_notes?: string;
  follow_up_date?: string;
  last_activity_at?: string;
}

interface SavedCompaniesKanbanProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function SavedCompaniesKanban({ isOpen, onClose }: SavedCompaniesKanbanProps) {
  // Core state
  const [companies, setCompanies] = useState<SavedCompany[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedIndustry, setSelectedIndustry] = useState('all');

  // Inline jobs state (GTM Pipeline redesign)
  const [jobsLoading, setJobsLoading] = useState<string | null>(null);
  const [companyJobs, setCompanyJobs] = useState<Record<string, InlineJob[]>>({});
  const [expandedJobsCompanies, setExpandedJobsCompanies] = useState<Set<string>>(new Set());
  const [appliedJobs, setAppliedJobs] = useState<Set<string>>(new Set());

  // Connect & Engage state
  const [connectEngageLoading, setConnectEngageLoading] = useState(false);
  const [connectEngageError, setConnectEngageError] = useState<string | null>(null);
  const [expandedTips, setExpandedTips] = useState<Set<string>>(new Set());
  const [networkingGuidance, setNetworkingGuidance] = useState<Array<{
    job_id: string;
    job_title: string;
    company: string;
    industry: string;
    networking_guidance: {
      target_connections: string[];
      target_roles: string[];
      connection_strategies: string[];
      industry_events: string[];
    };
  }>>([]);

  // Current context for networking panel
  const [currentNetworkingContext, setCurrentNetworkingContext] = useState<{
    company: SavedCompany | null;
    job: InlineJob | null;
    isSpeculative: boolean; // true for [Connect Anyway] without a job
  } | null>(null);

  // Email draft state
  const [selectedContactForEmail, setSelectedContactForEmail] = useState<Contact | null>(null);
  const [showClearAllConfirm, setShowClearAllConfirm] = useState(false);

  const { session } = useAuth();
  const toast = useToast();

  // Fetch saved companies from backend
  const fetchSavedCompanies = async () => {
    if (!session?.access_token) {
      setError('Please log in to view saved companies');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/api/companies/saved`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        setCompanies(data.companies || []);
        debugLog('📊 Fetched saved companies:', data.companies?.length || 0);
      } else {
        const errorData = await response.json();
        setError(errorData.detail || 'Failed to fetch saved companies');
      }
    } catch (err) {
      debugError('Error fetching saved companies:', err);
      setError('Failed to fetch saved companies');
    } finally {
      setLoading(false);
    }
  };

  // Delete company from saved list
  const deleteCompany = async (companyId: string) => {
    if (!session?.access_token) return;

    const company = companies.find(c => c.id === companyId);
    if (!company) {
      debugError('Company not found for deletion');
      return;
    }

    try {
      const response = await fetch(`${API_URL}/api/companies/saved/remove`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          company_name: company.company_data.name,
          chat_id: company.chat_id,
          source: company.source,
          company_id: company.company_id
        })
      });

      if (response.ok) {
        setCompanies(prev => prev.filter(c => c.id !== companyId));
        // Clear jobs for this company
        const companyName = company.company_data.name;
        setCompanyJobs(prev => {
          const newJobs = { ...prev };
          delete newJobs[companyName];
          return newJobs;
        });
        setExpandedJobsCompanies(prev => {
          const newSet = new Set(prev);
          newSet.delete(companyName);
          return newSet;
        });
        debugLog(`✅ Deleted company "${company.company_data.name}" from saved list`);
      } else {
        const errorData = await response.json();
        debugError('Failed to delete company:', errorData.detail || 'Unknown error');
      }
    } catch (err) {
      debugError('Error deleting company:', err);
    }
  };

  // Fetch jobs for a company (inline display)
  const fetchCompanyJobs = async (company: SavedCompany) => {
    if (!session?.access_token) {
      debugError('❌ No access token in session');
      setError('Authentication token missing. Please try logging out and back in.');
      return;
    }

    const companyName = company.company_data.name;
    const searchContext = company.search_context;

    debugLog('🔍 Fetching jobs for:', companyName);
    setJobsLoading(companyName);

    try {
      const response = await fetch(`${API_URL}/api/companies/${encodeURIComponent(companyName)}/jobs`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          search_context: searchContext
        })
      });

      if (response.ok) {
        const data = await response.json();
        let jobs: InlineJob[] = [];

        if (data.structured_jobs && data.structured_jobs.jobs) {
          debugLog('🤖 Using LLM-structured job data for:', companyName);
          jobs = data.structured_jobs.jobs.map((job: any, index: number) => ({
            id: `${companyName}-llm-${index + 1}`,
            title: job.title || 'Position Available',
            description: job.description || '',
            company: companyName,
            requirements: job.requirements === null ? '' : (job.requirements || ''),
            location: job.location === null ? '' : (job.location || ''),
            source_url: job.source_url === null ? '' : (job.source_url || job.application_url || ''),
            relevance_reason: job.relevance_reason || '',
            salary: job.salary || ''
          }));
        } else if (data.jobs_info) {
          debugLog('📝 Falling back to manual parsing for:', companyName);
          jobs = parseJobsText(data.jobs_info, companyName);
        }

        setCompanyJobs(prev => ({
          ...prev,
          [companyName]: jobs
        }));

        debugLog(`✅ Loaded ${jobs.length} jobs for ${companyName}`);
      } else {
        if (response.status === 401) {
          setError('Authentication failed. Please log out and log back in.');
        } else if (response.status === 403) {
          setError('Access denied. Please check your permissions.');
        } else {
          setError(`Failed to fetch jobs (Status: ${response.status})`);
        }
      }
    } catch (err) {
      debugError('Error fetching jobs:', err);
      setError('Network error while fetching jobs. Please check your connection.');
    } finally {
      setJobsLoading(null);
    }
  };

  // Parse jobs text into structured format (fallback)
  const parseJobsText = (jobsText: string, companyName: string): InlineJob[] => {
    const jobs: InlineJob[] = [];
    const lines = jobsText.split('\n').filter(line => line.trim());

    let currentJob: Partial<InlineJob> | null = null;
    let jobId = 1;

    for (const line of lines) {
      const trimmedLine = line.trim();

      const isJobTitle = (
        trimmedLine.match(/^\d+\.\s+[A-Z]/) ||
        trimmedLine.match(/^[•\-\*]\s+[A-Z]/) ||
        trimmedLine.match(/^(Senior|Junior|Lead|Principal|Staff|Director|Manager|Head of|VP of|Chief)\s+/) ||
        trimmedLine.match(/(Engineer|Developer|Manager|Analyst|Specialist|Coordinator|Associate|Intern)\s*$/i)
      );

      if (isJobTitle && trimmedLine.length < 100) {
        if (currentJob && currentJob.title) {
          jobs.push({
            ...currentJob,
            id: `${companyName}-${jobId++}`,
            company: companyName
          } as InlineJob);
        }

        const cleanTitle = trimmedLine
          .replace(/^\d+\.\s*/, '')
          .replace(/^[•\-\*]\s*/, '')
          .replace(/^#+\s*/, '')
          .trim();

        currentJob = {
          title: cleanTitle,
          description: ''
        };
      } else if (currentJob && trimmedLine) {
        currentJob.description = (currentJob.description || '') + (currentJob.description ? '\n' : '') + trimmedLine;
      }
    }

    if (currentJob && currentJob.title) {
      jobs.push({
        ...currentJob,
        id: `${companyName}-${jobId}`,
        company: companyName
      } as InlineJob);
    }

    if (jobs.length === 0 && jobsText.trim()) {
      jobs.push({
        id: `${companyName}-1`,
        title: `Available Positions at ${companyName}`,
        description: jobsText.trim(),
        company: companyName
      });
    }

    return jobs;
  };

  // Toggle jobs expansion for a company
  const toggleJobsExpansion = (companyName: string) => {
    setExpandedJobsCompanies(prev => {
      const newSet = new Set(prev);
      if (newSet.has(companyName)) {
        newSet.delete(companyName);
      } else {
        newSet.add(companyName);
      }
      return newSet;
    });
  };

  const openClearAllConfirm = () => setShowClearAllConfirm(true);

  const handleConfirmClearAll = async () => {
    setShowClearAllConfirm(false);
    for (const company of companies) {
      await deleteCompany(company.id);
    }
    toast.success('Saved list cleared', 'All saved companies have been removed.');
  };

  // ===== Phase 1 Tracking: Status Change Handler =====

  // Handle status change for a saved company
  const handleStatusChange = async (companyId: string, newStatus: CompanyStatus) => {
    if (!session?.access_token) return;

    const company = companies.find(c => c.id === companyId);
    if (!company) return;

    const oldStatus = company.status;
    debugLog(`📊 Status change: ${company.company_data.name} ${oldStatus} → ${newStatus}`);

    // Optimistic UI update
    setCompanies(prev => prev.map(c =>
      c.id === companyId
        ? {
            ...c,
            status: newStatus,
            previous_status: oldStatus,
            status_updated_at: new Date().toISOString(),
            // Auto-set applied_at when changing to 'applied'
            applied_at: newStatus === 'applied' && !c.applied_at
              ? new Date().toISOString()
              : c.applied_at,
          }
        : c
    ));

    try {
      // Update status via API
      const response = await fetch(`${API_URL}/api/companies/saved/${companyId}/status`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ status: newStatus })
      });

      if (!response.ok) {
        // Log the actual error details for debugging
        const errorData = await response.json().catch(() => ({}));
        debugError('Failed to update status:', {
          status: response.status,
          statusText: response.statusText,
          error: errorData
        });
        // Revert on failure
        setCompanies(prev => prev.map(c =>
          c.id === companyId ? { ...c, status: oldStatus } : c
        ));
        return;
      }

      // Log activity for status change
      await fetch(`${API_URL}/api/tracking/activities`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          activity_type: 'company_status_changed',
          company_id: companyId,
          metadata: {
            old_status: oldStatus,
            new_status: newStatus,
            company_name: company.company_data.name,
          }
        })
      });

      debugLog(`✅ Status updated and activity logged`);
    } catch (err) {
      debugError('Error updating status:', err);
      // Revert on error
      setCompanies(prev => prev.map(c =>
        c.id === companyId ? { ...c, status: oldStatus } : c
      ));
    }
  };

  // ===== GTM Pipeline Handlers =====

  // Handle [Connect First] click - show networking guidance for a specific job
  const handleConnectFirst = async (company: SavedCompany, job: InlineJob) => {
    debugLog('🤝 Connect First clicked:', company.company_data.name, job.title);

    // Clear previous email draft when switching companies/jobs
    setSelectedContactForEmail(null);

    setCurrentNetworkingContext({
      company,
      job,
      isSpeculative: false
    });

    // Fetch networking guidance for this specific job
    await fetchNetworkingGuidanceForJob(company, job);
  };

  // Handle [Apply & Track] click - log intent and open external job
  const handleApplyTrack = async (company: SavedCompany, job: InlineJob) => {
    debugLog('📝 Apply & Track clicked:', company.company_data.name, job.title);

    // Mark job as applied (optimistic UI)
    setAppliedJobs(prev => new Set([...prev, job.id]));

    // Log intent to backend (fire and forget for now)
    try {
      await fetch(`${API_URL}/api/jobs/track-intent`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session?.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          job_id: job.id,
          job_title: job.title,
          company_name: company.company_data.name,
          company_id: company.company_id,
          intent_type: 'apply',
          job_url: job.source_url
        })
      });
      debugLog('✅ Logged apply intent');
    } catch (err) {
      debugError('Failed to log apply intent:', err);
    }

    // Open external job URL
    if (job.source_url) {
      window.open(job.source_url, '_blank', 'noopener,noreferrer');
    }

    // Show toast or modal for follow-up (simplified for now)
    // TODO: Add ApplyIntentModal component for Phase 2
  };

  // Handle [Connect Anyway] click - networking without a specific job (Tier B/C)
  const handleConnectAnyway = async (company: SavedCompany) => {
    debugLog('🤝 Connect Anyway clicked:', company.company_data.name);

    // Clear previous email draft when switching companies
    setSelectedContactForEmail(null);

    setCurrentNetworkingContext({
      company,
      job: null,
      isSpeculative: true
    });

    // Fetch speculative networking guidance
    await fetchSpeculativeNetworkingGuidance(company);
  };

  // Handle [Save for Job Alerts] click
  const handleSaveForAlerts = async (company: SavedCompany) => {
    debugLog('🔔 Save for Alerts clicked:', company.company_data.name);

    // TODO: Implement job alert subscription
    // For now, just show a confirmation
    toast.info('Alerts enabled', `You'll be notified when new jobs are posted at ${company.company_data.name}`);
  };

  // Fetch networking guidance for a specific job
  const fetchNetworkingGuidanceForJob = async (company: SavedCompany, job: InlineJob) => {
    if (!session?.access_token) return;

    setConnectEngageLoading(true);
    setConnectEngageError(null);

    try {
      const response = await fetch(`${API_URL}/api/jobs/connect-engage`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          job_id: job.id,
          job_title: job.title,
          company_name: company.company_data.name,
          industry: company.company_data.industry,
          search_context: company.search_context
        })
      });

      if (response.ok) {
        const data = await response.json();
        // Handle both array and single object response
        const guidance = Array.isArray(data) ? data : [data];
        setNetworkingGuidance(guidance);
        debugLog('✅ Fetched networking guidance');
      } else {
        const errorData = await response.json();
        // Handle Pydantic validation errors (detail can be array of objects)
        const errorMsg = typeof errorData.detail === 'string'
          ? errorData.detail
          : Array.isArray(errorData.detail)
            ? errorData.detail.map((e: any) => e.msg || JSON.stringify(e)).join(', ')
            : 'Failed to fetch networking guidance';
        setConnectEngageError(errorMsg);
      }
    } catch (err) {
      debugError('Error fetching networking guidance:', err);
      setConnectEngageError('Failed to fetch networking guidance');
    } finally {
      setConnectEngageLoading(false);
    }
  };

  // Fetch speculative networking guidance (no specific job)
  const fetchSpeculativeNetworkingGuidance = async (company: SavedCompany) => {
    if (!session?.access_token) return;

    setConnectEngageLoading(true);
    setConnectEngageError(null);

    try {
      const response = await fetch(`${API_URL}/api/jobs/connect-engage`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          job_id: `speculative-${company.company_data.name}`,
          job_title: 'General Networking',
          company_name: company.company_data.name,
          industry: company.company_data.industry,
          search_context: company.search_context,
          is_speculative: true
        })
      });

      if (response.ok) {
        const data = await response.json();
        const guidance = Array.isArray(data) ? data : [data];
        setNetworkingGuidance(guidance);
        debugLog('✅ Fetched speculative networking guidance');
      } else {
        const errorData = await response.json();
        // Handle Pydantic validation errors (detail can be array of objects)
        const errorMsg = typeof errorData.detail === 'string'
          ? errorData.detail
          : Array.isArray(errorData.detail)
            ? errorData.detail.map((e: any) => e.msg || JSON.stringify(e)).join(', ')
            : 'Failed to fetch networking guidance';
        setConnectEngageError(errorMsg);
      }
    } catch (err) {
      debugError('Error fetching speculative networking guidance:', err);
      setConnectEngageError('Failed to fetch networking guidance');
    } finally {
      setConnectEngageLoading(false);
    }
  };

  // Clear networking guidance
  const clearNetworkingGuidance = () => {
    setNetworkingGuidance([]);
    setConnectEngageError(null);
    setCurrentNetworkingContext(null);
    setSelectedContactForEmail(null); // Also clear email draft
  };

  // Handle draft email request from contact card
  const handleDraftEmail = (contact: Contact) => {
    debugLog('📧 Draft Email clicked:', contact.full_name);
    setSelectedContactForEmail(contact);
  };

  // Close email draft panel
  const handleCloseEmailDraft = () => {
    setSelectedContactForEmail(null);
  };

  // Remove individual networking guidance item
  const removeNetworkingGuidance = (jobId: string) => {
    setNetworkingGuidance(prev => prev.filter(guidance => guidance.job_id !== jobId));
    if (networkingGuidance.length <= 1) {
      setCurrentNetworkingContext(null);
    }
  };

  // Toggle tips visibility
  const toggleTips = (jobId: string) => {
    setExpandedTips(prev => {
      const newSet = new Set(prev);
      if (newSet.has(jobId)) {
        newSet.delete(jobId);
      } else {
        newSet.add(jobId);
      }
      return newSet;
    });
  };

  // Filter companies based on search and industry
  const filteredCompanies = companies.filter(company => {
    const matchesSearch = !searchQuery ||
      company.company_data.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      company.company_data.industry.toLowerCase().includes(searchQuery.toLowerCase());

    const matchesIndustry = selectedIndustry === 'all' ||
      company.company_data.industry === selectedIndustry;

    return matchesSearch && matchesIndustry;
  });

  // Get unique industries for filter
  const industries = [...new Set(companies.map(c => c.company_data.industry))];

  // Get all companies for the company list (Phase 1: show all statuses with dropdown)
  // Previously filtered to only 'interested', now showing all for pipeline tracking
  const interestedCompanies = filteredCompanies;

  useEffect(() => {
    if (isOpen) {
      fetchSavedCompanies();
    }
  }, [isOpen, session?.access_token]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn">
      {/* Compact Header */}
      <div className="border-b bg-white">
        {/* Title Row */}
        <div className="flex items-center justify-between px-6 py-4">
          <div>
            <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2" style={{ fontFamily: 'var(--font-family-serif)' }}>
              <Building className="w-5 h-5 text-[var(--color-accent)]" />
              Saved Companies
            </h2>
            <p className="text-sm text-gray-500 mt-0.5 ml-7">Your pipeline</p>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors cursor-pointer"
          >
            <X className="w-6 h-6 text-gray-400 hover:text-gray-600" />
          </button>
        </div>

        {/* Controls Row */}
        <div className="flex items-center gap-3 px-6 pb-3">
          <div className="flex-1 relative">
            <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search companies..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-1.5 border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-accent-light)] focus:border-[var(--color-accent)] text-sm"
            />
          </div>
          <div className="flex items-center gap-2">
            <Filter className="w-4 h-4 text-gray-500" />
            <select
              value={selectedIndustry}
              onChange={(e) => setSelectedIndustry(e.target.value)}
              className="border border-[var(--color-border)] rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-[var(--color-accent-light)] focus:border-[var(--color-accent)] text-sm"
            >
              <option value="all">All Industries</option>
              {industries.map(industry => (
                <option key={industry} value={industry}>{industry}</option>
              ))}
            </select>
          </div>
          <div className="text-xs text-gray-500">
            {filteredCompanies.length} of {companies.length} companies
          </div>
        </div>
      </div>

      {/* 2-Panel Layout: MY COMPANIES + CONNECT & ENGAGE */}
      <div className="flex-1 overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <div className="w-8 h-8 border-2 border-[var(--color-accent)] border-t-transparent rounded-full animate-spin mx-auto mb-4" />
              <p className="text-gray-600">Loading saved companies...</p>
            </div>
          </div>
        ) : error ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <p className="text-red-600 mb-4">{error}</p>
              <button
                onClick={fetchSavedCompanies}
                className="px-4 py-2 bg-[var(--color-accent)] text-white rounded-lg hover:bg-[var(--color-accent-hover)]"
              >
                Retry
              </button>
            </div>
          </div>
        ) : (
          <div className="flex h-full gap-4 p-4">
            {/* Left Panel: MY COMPANIES (with inline jobs) */}
            <KanbanCompanyList
              companies={interestedCompanies}
              jobsLoading={jobsLoading}
              companyJobs={companyJobs}
              expandedJobsCompanies={expandedJobsCompanies}
              appliedJobs={appliedJobs}
              onDeleteCompany={deleteCompany}
              onFetchJobs={fetchCompanyJobs}
              onToggleJobs={toggleJobsExpansion}
              onClearAll={openClearAllConfirm}
              onConnectFirst={handleConnectFirst}
              onApplyTrack={handleApplyTrack}
              onConnectAnyway={handleConnectAnyway}
              onSaveForAlerts={handleSaveForAlerts}
              onStatusChange={handleStatusChange}
            />

            {/* Right Panel: CONNECT & ENGAGE */}
            <KanbanNetworkingPanel
              networkingGuidance={networkingGuidance}
              connectEngageLoading={connectEngageLoading}
              connectEngageError={connectEngageError}
              expandedTips={expandedTips}
              shortlistedJobsCount={currentNetworkingContext ? 1 : 0}
              currentContext={currentNetworkingContext}
              onToggleTips={toggleTips}
              onRemove={removeNetworkingGuidance}
              onClearAll={clearNetworkingGuidance}
              onGenerate={() => {
                if (currentNetworkingContext?.company) {
                  if (currentNetworkingContext.job) {
                    fetchNetworkingGuidanceForJob(
                      currentNetworkingContext.company,
                      currentNetworkingContext.job
                    );
                  } else {
                    fetchSpeculativeNetworkingGuidance(currentNetworkingContext.company);
                  }
                }
              }}
              onRetry={() => {
                if (currentNetworkingContext?.company) {
                  if (currentNetworkingContext.job) {
                    fetchNetworkingGuidanceForJob(
                      currentNetworkingContext.company,
                      currentNetworkingContext.job
                    );
                  } else {
                    fetchSpeculativeNetworkingGuidance(currentNetworkingContext.company);
                  }
                }
              }}
              onDraftEmail={handleDraftEmail}
            />

            {/* Email Draft Panel - shown when a contact is selected */}
            {selectedContactForEmail && currentNetworkingContext?.company && (
              <div className="flex-1 min-w-[380px]">
                <EmailDraftPanel
                  contact={{
                    id: selectedContactForEmail.id,
                    full_name: selectedContactForEmail.full_name,
                    current_title: selectedContactForEmail.current_title,
                    contact_type: selectedContactForEmail.contact_type,
                    email: selectedContactForEmail.email,
                    linkedin_url: selectedContactForEmail.linkedin_url,
                  }}
                  company={{
                    company_id: currentNetworkingContext.company.company_id,
                    name: currentNetworkingContext.company.company_data.name,
                    domain: currentNetworkingContext.company.company_data.domain,
                    industry: currentNetworkingContext.company.company_data.industry,
                    location: currentNetworkingContext.company.company_data.location,
                    tier: currentNetworkingContext.company.company_data.tier || 'B',
                    // Note: match_reasons are user-centric (why matched), signals should be company-centric
                    // TODO: Add dedicated company signals field (e.g., funding, growth, news) for better personalization
                    signals: currentNetworkingContext.company.company_data.match_reasons || [],
                  }}
                  job={currentNetworkingContext.job ? {
                    job_id: currentNetworkingContext.job.id,
                    title: currentNetworkingContext.job.title,
                    description: currentNetworkingContext.job.description,
                  } : undefined}
                  onClose={handleCloseEmailDraft}
                />
              </div>
            )}
          </div>
        )}
      </div>

      <ConfirmModal
        isOpen={showClearAllConfirm}
        onClose={() => setShowClearAllConfirm(false)}
        title="Remove all saved companies?"
        message="Are you sure you want to remove all saved companies? This cannot be undone."
        confirmLabel="Remove all"
        cancelLabel="Cancel"
        variant="danger"
        onConfirm={handleConfirmClearAll}
      />
    </div>
  );
}
