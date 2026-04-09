// frontend/components/dashboard/SavedCompaniesKanban.tsx
// Parent component — Prospects (left) + stacked Connect / Email detail (right)

import React, { useState, useEffect } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { Search, X, Building2, ChevronLeft, PanelLeftClose, Sparkles, User, MessageSquare, ChevronDown } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { debugLog, debugError } from '../../lib/debugLog';
import { ConfirmModal } from '../ui/ConfirmModal';
import KanbanCompanyList from './KanbanCompanyList';
import KanbanNetworkingPanel from './KanbanNetworkingPanel';
import ApplicationMaterialsModal from './ApplicationMaterialsModal';
import type { InlineJob } from './InlineJobCard';
import { EmailDraftPanel } from '../engage';
import type { Contact } from '../contacts';
import { Spinner } from '../ui/ios-spinner';
import { matchQualityFromCompanyData } from '@/lib/matchQuality';
import type { SavedCompany } from '../opportunities/mappers';
import { apiClient, ApiError } from '@/lib/apiClient';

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
  const [applicationModalContext, setApplicationModalContext] = useState<{
    companyId: string | null;
    companyName: string;
    jobId: string | null;
    jobTitle: string;
  } | null>(null);

  const { session } = useAuth();
  const toast = useToast();

  useEffect(() => {
    const appliedJobIds = companies.flatMap((company) => {
      if (company.status !== 'applied') return [];
      const matchingJobs = company.company_data.matching_jobs || [];
      return matchingJobs
        .map((job: any) => String(job.id || ''))
        .filter(Boolean);
    });
    if (appliedJobIds.length > 0) {
      setAppliedJobs((prev) => new Set([...prev, ...appliedJobIds]));
    }
  }, [companies]);

  // Fetch saved companies from backend
  const fetchSavedCompanies = async () => {
    if (!session?.access_token) {
      setError('Please log in to view saved companies');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data: any = await apiClient('/api/companies/saved', {
        method: 'GET',
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      // TD1-7: List endpoints return {data, count}.
      setCompanies(data.data || []);
      debugLog('📊 Fetched saved companies:', data.data?.length || 0);
    } catch (err) {
      debugError('Error fetching saved companies:', err);
      setError(err instanceof ApiError ? err.message : 'Failed to fetch saved companies');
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
      await apiClient('/api/companies/saved/remove', {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: JSON.stringify({
          company_name: company.company_data.name,
          chat_id: company.chat_id,
          source: company.source,
          company_id: company.company_id,
        }),
      });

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
      const data: any = await apiClient(`/api/companies/${encodeURIComponent(companyName)}/jobs`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: JSON.stringify({ search_context: searchContext }),
      });
        let jobs: InlineJob[] = [];

        if (data.structured_jobs && data.structured_jobs.jobs) {
          debugLog('🤖 Using LLM-structured job data for:', companyName);
          jobs = data.structured_jobs.jobs.map((job: any, index: number) => ({
            id: job.id || `${companyName}-llm-${index + 1}`,
            db_job_id: job.id || undefined,
            company_id: job.company_id || company.company_id,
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
    } catch (err) {
      debugError('Error fetching jobs:', err);
      if (err instanceof ApiError && err.status === 401) {
        setError('Authentication failed. Please log out and log back in.');
      } else if (err instanceof ApiError && err.status === 403) {
        setError('Access denied. Please check your permissions.');
      } else {
        setError('Network error while fetching jobs. Please check your connection.');
      }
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
      await apiClient(`/api/companies/saved/${companyId}/status`, {
        method: 'PATCH',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: JSON.stringify({
          status: newStatus,
          rejection_reason,
          rejection_reason_detail,
        }),
      });

      // Log activity for status change
      await apiClient('/api/tracking/activities', {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: JSON.stringify({
          activity_type: 'company_status_changed',
          company_id: companyId,
          metadata: {
            old_status: oldStatus,
            new_status: newStatus,
            company_name: company.company_data.name,
            rejection_reason,
          },
        }),
      });

      debugLog(`✅ Status updated and activity logged`);
      return true;
    } catch (err) {
      debugError('Failed to update status:', err);
      // Revert on failure
      setCompanies(prev => prev.map(c =>
        c.id === companyId ? { ...c, status: oldStatus } : c
      ));
      return false;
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

  // Handle [Apply & Track] click - open job URL + persist "applied" status to DB
  const handleApplyTrack = async (company: SavedCompany, job: InlineJob) => {
    debugLog('📝 Apply & Track clicked:', company.company_data.name, job.title);

    if (appliedJobs.has(job.id)) {
      router.push('/app/tracking');
      return;
    }

    // Open external job URL immediately
    if (job.source_url) {
      window.open(job.source_url, '_blank', 'noopener,noreferrer');
    }

    // BUG-1: Persist company status to "applied" using the same path as StatusDropdown
    const persisted = await handleStatusChange(company.id, 'applied');
    if (!persisted) {
      setAppliedJobs(prev => {
        const next = new Set(prev);
        next.delete(job.id);
        return next;
      });
      toast.error('Could not update application status', 'The company was not marked as applied.');
      return;
    }

    setAppliedJobs(prev => new Set([...prev, job.id]));

    const companyId = company.company_id || company.company_data.id || job.company_id || null;
    const jobId = job.db_job_id || null;

    if (!companyId || !jobId) {
      toast.info(
        'Cover letter unavailable for this job',
        'This card does not have a canonical job record yet, so application materials cannot be generated.'
      );
      return;
    }

    setApplicationModalContext({
      companyId,
      companyName: company.company_data.name,
      jobId,
      jobTitle: job.title,
    });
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
      const data: any = await apiClient('/api/jobs/connect-engage', {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: JSON.stringify({ shortlisted_job_ids: [job.id] }),
      });
      const guidance = Array.isArray(data) ? data : [data];
      setNetworkingGuidance(guidance);
      debugLog('✅ Fetched networking guidance');
    } catch (err) {
      debugError('Error fetching networking guidance:', err);
      if (err instanceof ApiError) {
        const detail = (err.body as any)?.detail;
        const errorMsg = typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
            ? detail.map((e: any) => e.msg || JSON.stringify(e)).join(', ')
            : err.message;
        setConnectEngageError(errorMsg);
      } else {
        setConnectEngageError('Failed to fetch networking guidance');
      }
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
      const data: any = await apiClient('/api/jobs/connect-engage', {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: JSON.stringify({ shortlisted_job_ids: [] }),
      });
      const guidance = Array.isArray(data) ? data : [data];
      setNetworkingGuidance(guidance);
      debugLog('✅ Fetched speculative networking guidance');
    } catch (err) {
      debugError('Error fetching speculative networking guidance:', err);
      if (err instanceof ApiError) {
        const detail = (err.body as any)?.detail;
        const errorMsg = typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
            ? detail.map((e: any) => e.msg || JSON.stringify(e)).join(', ')
            : err.message;
        setConnectEngageError(errorMsg);
      } else {
        setConnectEngageError('Failed to fetch networking guidance');
      }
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
    // Safety check for malformed company data
    if (!company?.company_data) return false;

    const industry = company.company_data.industry || 'Various';
    const name = company.company_data.name || '';

    const matchesSearch = !searchQuery ||
      name.toLowerCase().includes(searchQuery.toLowerCase()) ||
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
          <div className="flex items-center gap-3">
            <h1 className="section-header-title">Shortlist</h1>
            {session?.access_token && (
              <span 
                className="px-2.5 py-0.5 rounded-full bg-[var(--color-accent-subtle)] text-[var(--color-accent)] text-[11px] font-bold tabular-nums mt-0.5 ring-1 ring-[var(--color-accent)]/10" 
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                {filteredCompanies.length} / {companies.length}
              </span>
            )}
          </div>
          <p className="section-header-subtitle">
            Manage your target companies and track your application progress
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
              <div className="relative">
                <select
                  value={selectedIndustry}
                  onChange={(e) => setSelectedIndustry(e.target.value)}
                  className="appearance-none rounded-full border pl-3 pr-8 py-1.5 text-[13px] focus:outline-none bg-white cursor-pointer max-w-[135px] truncate"
                  style={{ borderColor: 'var(--landing-border)', color: 'var(--landing-text)' }}
                >
                  <option value="all">All industries</option>
                  {industries.map(industry => (
                    <option key={industry} value={industry}>{industry}</option>
                  ))}
                </select>
                <ChevronDown className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none opacity-50" style={{ color: 'var(--landing-text)' }} />
              </div>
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
                    className="inline-flex items-center cursor-pointer justify-center gap-2 px-[18px] py-[9px] font-[14px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 shadow-sm hover:shadow-md"
                    style={{ backgroundColor: 'var(--color-accent)', color: 'var(--color-text-inverse)', fontFamily: 'var(--font-family-card)' }}
                  >
                    <User className="w-4 h-4" />
                    Sign up
                  </button>
                  <button
                    onClick={handleExplore}
                    className="inline-flex items-center cursor-pointer justify-center gap-2 px-[18px] py-[9px] font-[14px] min-w-[160px] font-bold rounded-xl transition-all active:scale-95 border bg-white/80 hover:bg-white hover:shadow-md"
                    style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)', fontFamily: 'var(--font-family-card)' }}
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
                          match_quality: matchQualityFromCompanyData(
                            currentNetworkingContext.company.company_data
                          ),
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

      <ApplicationMaterialsModal
        isOpen={Boolean(applicationModalContext)}
        onClose={() => setApplicationModalContext(null)}
        companyId={applicationModalContext?.companyId ?? null}
        companyName={applicationModalContext?.companyName ?? ''}
        jobId={applicationModalContext?.jobId ?? null}
        jobTitle={applicationModalContext?.jobTitle ?? ''}
      />
    </div>
  );
}
