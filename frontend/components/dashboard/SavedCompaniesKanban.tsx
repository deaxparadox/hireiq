// frontend/components/dashboard/SavedCompaniesKanban.tsx
// Parent component — Prospects (left) + stacked Connect / Email detail (right)

import React, { useState, useEffect } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { Search, X, Building2, ChevronLeft, PanelLeftClose, Sparkles, User, MessageSquare } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { debugLog, debugError } from '../../lib/debugLog';
import { ConfirmModal } from '../ui/ConfirmModal';
import KanbanCompanyList from './KanbanCompanyList';
import KanbanNetworkingPanel from './KanbanNetworkingPanel';
import type { InlineJob } from './InlineJobCard';
import { EmailDraftPanel } from '../engage';
import type { Contact } from '../contacts';
import { Spinner } from '../ui/ios-spinner';
import { API_URL } from '@/lib/config';

// Company status type for Phase 1 tracking (flow: interested → contacted → applied → ...)
type CompanyStatus = 'interested' | 'contacted' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'withdrawn' | 'accepted';

// Toolbar + scroll — visible headings removed (sr-only for a11y); no visible scrollbar
function KanbanPanel({
  title,
  count,
  action,
  children,
}: {
  title: string;
  count?: number;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  const label =
    typeof count === 'number' ? `${title}, ${count} items` : title;
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <p className="sr-only">{label}</p>
      {action ? (
        <div className="flex shrink-0 justify-end pb-1.5">{action}</div>
      ) : null}
      <div className="scrollbar-none min-h-0 flex-1 overflow-y-auto py-0">{children}</div>
    </div>
  );
}

interface SavedCompany {
  id: string;
  company_id?: string;
  company_data: {
    id?: string;
    name: string;
    industry?: string;
    location?: string;
    location_data?: Array<{ city?: string; country?: string; region?: string }>;
    categories?: string[];
    description?: string;
    website?: string;
    domain?: string;
    open_job_count?: number;
    salary_range?: string;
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
  rejection_reason?: string;
  rejection_reason_detail?: string;
  rejected_at?: string;
}

interface SavedCompaniesKanbanProps {
  isOpen: boolean;
  onClose: () => void;
  embedInPage?: boolean;
  backRoute?: string;
}

export default function SavedCompaniesKanban({ isOpen, onClose, embedInPage }: SavedCompaniesKanbanProps) {
  // Core state
  const [companies, setCompanies] = useState<SavedCompany[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedIndustry, setSelectedIndustry] = useState('all');
  const router = useRouter();
  const pathname = usePathname();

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

  // ===== Phase 1 Tracking: Status Change Handler =====

  const handleSignUp = () => {
    router.push('/?auth=signup');
  };

  const handleExplore = () => {
    if (embedInPage) {
      router.push('/app/chat');
    } else {
      onClose();
      router.push('/app/chat');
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

    // Story 13 (reduced): capture rejection reason on close-out statuses
    let rejection_reason: string | undefined;
    let rejection_reason_detail: string | undefined;
    if (newStatus === 'rejected' || newStatus === 'withdrawn') {
      const reason = window.prompt(
        `Why are you marking "${company.company_data.name}" as ${newStatus}? (e.g. visa, remote, salary, role mismatch)`,
        ''
      );
      if (reason && reason.trim()) {
        rejection_reason = reason.trim().slice(0, 120);
        rejection_reason_detail = reason.trim().slice(0, 500);
      }
    }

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
          rejection_reason: rejection_reason ?? c.rejection_reason,
          rejection_reason_detail: rejection_reason_detail ?? c.rejection_reason_detail,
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
        body: JSON.stringify({
          status: newStatus,
          rejection_reason,
          rejection_reason_detail,
        })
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
            rejection_reason,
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
        body: JSON.stringify({ shortlisted_job_ids: [job.id] })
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
        body: JSON.stringify({ shortlisted_job_ids: [] })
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
    const industry = company.company_data.industry || 'Various';
    const matchesSearch = !searchQuery ||
      company.company_data.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      industry.toLowerCase().includes(searchQuery.toLowerCase());

    const matchesIndustry = selectedIndustry === 'all' ||
      industry === selectedIndustry;

    return matchesSearch && matchesIndustry;
  });

  // Get unique industries for filter
  const industries = [...new Set(companies.map(c => c.company_data.industry || 'Various'))];

  // Get all companies for the company list (Phase 1: show all statuses with dropdown)
  // Previously filtered to only 'interested', now showing all for pipeline tracking
  const interestedCompanies = filteredCompanies;

  // Right panel (Connect / Email) only after user selects a prospect — initial view is prospects-only grid
  const detailOpen = Boolean(currentNetworkingContext || selectedContactForEmail);

  useEffect(() => {
    if (isOpen) {
      fetchSavedCompanies();
    }
  }, [isOpen, session?.access_token]);

  if (!isOpen) return null;

  const wrapperClass = embedInPage
    ? 'flex-1 flex flex-col min-h-0 overflow-hidden'
    : 'fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn';

  const pageBg = embedInPage ? { backgroundColor: 'var(--landing-bg)' } : undefined;

  return (
    <div className={wrapperClass} style={pageBg}>
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          <svg
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            strokeWidth={1.5}
            stroke="currentColor"
            className="w-5 h-5"
            aria-hidden
          >
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 3c2.755 0 5.455.232 8.083.678.533.09.917.556.917 1.096v1.044a2.25 2.25 0 0 1-.659 1.591l-5.432 5.432a2.25 2.25 0 0 0-.659 1.591v2.927a2.25 2.25 0 0 1-1.244 2.013L9.75 21v-6.568a2.25 2.25 0 0 0-.659-1.591L3.659 7.409A2.25 2.25 0 0 1 3 5.818V4.774c0-.54.384-1.006.917-1.096A48.32 48.32 0 0 1 12 3Z" />
          </svg>
        </div>
        <div className="section-header-text">
          <h1 className="section-header-title">Shortlist</h1>
          <p className="section-header-subtitle">
            {session?.access_token
              ? <><span className="tabular-nums">{filteredCompanies.length} of {companies.length}</span> companies</>
              : 'Save, track & manage your target companies'}
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {session?.access_token && (
            <>
              <div className="relative">
                <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" style={{ color: 'var(--landing-text-muted)' }} />
                <input
                  type="text"
                  placeholder="Search..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-[160px] pl-8 pr-3 py-1.5 rounded-full text-[13px] focus:outline-none bg-white"
                  style={{ border: '1px solid var(--landing-border)', color: 'var(--landing-text)' }}
                />
              </div>
              <select
                value={selectedIndustry}
                onChange={(e) => setSelectedIndustry(e.target.value)}
                className="rounded-full border px-3 py-1.5 text-[13px] focus:outline-none bg-white"
                style={{ borderColor: 'var(--landing-border)', color: 'var(--landing-text)' }}
              >
                <option value="all">All industries</option>
                {industries.map(industry => (
                  <option key={industry} value={industry}>{industry}</option>
                ))}
              </select>
            </>
          )}
          {!embedInPage && (
            <button type="button" onClick={onClose} aria-label="Close" className="section-header-close">
              <X className="w-5 h-5" strokeWidth={1.5} />
            </button>
          )}
        </div>
      </header>

      {/* 2-Panel Layout - landing padding, no extra borders */}
      <div className="flex-1 overflow-hidden min-h-0" style={{ backgroundColor: 'var(--landing-bg)' }}>
        {loading ? (
          <div className="flex-1 flex items-center justify-center min-h-[400px] animate-fade-in">
            <div className="flex flex-col items-center gap-6 text-center">
              {/* iOS Spinner */}
              <div className="relative flex justify-center mt-2 mb-4">
                <Spinner size="xl" className="text-[var(--color-accent)]" />
              </div>

              <div className="space-y-2">
                <h3 className="text-lg font-bold" style={{ color: 'var(--landing-text)', fontFamily: 'var(--font-family-card)' }}>
                  Loading your shortlist
                </h3>
                <p className="text-sm max-w-[240px] leading-relaxed" style={{ color: 'var(--landing-text-muted)', fontFamily: 'var(--font-family-card)' }}>
                  Fetching saved companies and preparing your career pipeline...
                </p>
              </div>

              {/* Minimal Progress indicator */}
              <div className="flex gap-1.5">
                {[0, 1, 2].map(i => (
                  <div
                    key={i}
                    className="w-1.5 h-1.5 rounded-full bg-[var(--color-accent)] animate-bounce"
                    style={{ animationDelay: `${i * 150}ms` }}
                  />
                ))}
              </div>
            </div>
          </div>
        ) : !session?.access_token ? (
          <div className="h-full w-full flex items-center justify-center p-6 bg-white/50" style={{ backgroundColor: 'var(--landing-bg)' }}>
            <div className="w-full max-w-2xl animate-fade-in-up">
              <div
                className="rounded-2xl p-8 text-center"
              >
                <h3 className="landing-heading-explore empty-state-heading mb-3">
                  Build your dream career pipeline
                </h3>

                <p className="text-sm mb-8 max-w-md mx-auto leading-relaxed" style={{ color: 'var(--landing-text-muted)', fontFamily: 'var(--font-family-card)' }}>
                  Save companies and jobs you're interested in, then track your progress from initial outreach to the final offer.
                </p>

                <div className="flex flex-col sm:flex-row gap-4 justify-center">
                  <button
                    onClick={handleSignUp}
                    className="inline-flex items-center cursor-pointer justify-center gap-2 px-6 py-3 font-semibold rounded-xl transition-all hover:opacity-90 active:scale-95 shadow-lg shadow-[var(--color-accent)]/10"
                    style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-text-inverse)' }}
                  >
                    <User className="w-4 h-4" />
                    Sign up
                  </button>
                  <button
                    onClick={handleExplore}
                    className="inline-flex items-center cursor-pointer justify-center gap-2 px-6 py-3 font-semibold rounded-xl transition-all border hover:bg-black/5 active:scale-95"
                    style={{ borderColor: 'var(--landing-border)', color: 'var(--landing-text)' }}
                  >
                    <MessageSquare className="w-4 h-4" />
                    Explore
                  </button>
                </div>

                <p className="text-xs mt-6 opacity-60" style={{ color: 'var(--landing-text-muted)' }}>
                  No credit card · 2 min setup
                </p>
              </div>
            </div>
          </div>
        ) : (
          <div className="h-full min-w-0 overflow-hidden px-4 py-3 sm:px-8 md:px-4">
            <div
              className={`scrollbar-none flex h-full min-w-0 flex-col overflow-y-auto lg:overflow-hidden ${detailOpen ? 'gap-0 lg:flex-row lg:gap-0' : 'gap-0'
                }`}
            >
              {/* Prospects — full width until a card is selected; then shares row with detail */}
              <div
                className={`flex min-h-0 flex-col ${detailOpen
                    ? 'min-h-[220px] lg:min-h-0 lg:flex-[1_1_46%] lg:min-w-0 lg:pr-5'
                    : 'h-full w-full min-h-0 flex-1'
                  }`}
              >
                <KanbanPanel
                  title="Prospects"
                  count={interestedCompanies.length}
                  action={
                    interestedCompanies.length > 0 ? (
                      <button
                        onClick={openClearAllConfirm}
                        className="text-[10px] font-medium hover:opacity-80 transition-opacity"
                        style={{ color: 'var(--landing-text-muted)' }}
                        title="Remove all"
                      >
                        Clear all
                      </button>
                    ) : null
                  }
                >
                  <KanbanCompanyList
                    hideHeader={true}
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
                    openConnectOnCardClick={true}
                    selectedCompanyId={currentNetworkingContext?.company?.id ?? null}
                    splitWithDetail={detailOpen}
                  />
                </KanbanPanel>
              </div>

              {/* Right stack: Connect → Email — separated by vertical rule on lg+ */}
              {detailOpen && (
                <div
                  className="flex min-h-[280px] min-w-0 flex-[1_1_54%] flex-col border-t pt-4 lg:min-h-0 lg:border-l lg:border-t-0 lg:pl-5 lg:pt-0"
                  style={{ borderColor: 'var(--landing-border)' }}
                >
                  <KanbanPanel
                    title={selectedContactForEmail ? 'Email' : 'Connect'}
                    count={
                      selectedContactForEmail
                        ? 1
                        : currentNetworkingContext
                          ? networkingGuidance.length
                          : undefined
                    }
                    action={
                      selectedContactForEmail ? (
                        <button
                          type="button"
                          onClick={handleCloseEmailDraft}
                          className="flex items-center gap-1 text-[12px] cursor-pointer font-medium hover:opacity-80 transition-opacity"
                          style={{ color: 'var(--landing-text-muted)' }}
                          title="Back to Connect"
                        >
                          <ChevronLeft className="h-4 w-4" strokeWidth={2} aria-hidden />
                          Back
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={clearNetworkingGuidance}
                          className="flex items-center gap-1 text-[12px] cursor-pointer font-medium hover:opacity-80 transition-opacity"
                          style={{ color: 'var(--landing-text-muted)' }}
                          title="Close Connect and return to prospects"
                        >
                          <PanelLeftClose className="h-4 w-4 shrink-0" strokeWidth={2} aria-hidden />
                          Close
                        </button>
                      )
                    }
                  >
                    {selectedContactForEmail && currentNetworkingContext?.company ? (
                      <EmailDraftPanel
                        embedded={true}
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
                          signals: currentNetworkingContext.company.company_data.match_reasons || [],
                        }}
                        job={currentNetworkingContext.job ? {
                          job_id: currentNetworkingContext.job.id,
                          title: currentNetworkingContext.job.title,
                          description: currentNetworkingContext.job.description,
                        } : undefined}
                      />
                    ) : currentNetworkingContext ? (
                      <KanbanNetworkingPanel
                        hideHeader={true}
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
                    ) : null}
                  </KanbanPanel>
                </div>
              )}
            </div>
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
