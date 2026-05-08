// frontend/hooks/usePipelineState.ts
// Custom hook owning all state + handlers for SavedCompaniesKanban

import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/components/ui/Toast';
import { useRateLimitCooldown } from '@/hooks/useRateLimitCooldown';
import { debugLog, debugError } from '@/lib/debugLog';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import type { InlineJob } from '@/components/dashboard/InlineJobCard';
import type { Contact } from '@/components/contacts';
import type { SavedCompany } from '@/components/opportunities/mappers';

export type CompanyStatus =
  | 'interested'
  | 'contacted'
  | 'applied'
  | 'interviewing'
  | 'offer'
  | 'rejected'
  | 'withdrawn'
  | 'accepted';

interface CompanyJobsResponse {
  structured_jobs?: {
    jobs: Array<{
      id?: string;
      company_id?: string;
      title?: string;
      description?: string;
      requirements?: string | null;
      location?: string | null;
      source_url?: string | null;
      application_url?: string;
      relevance_reason?: string;
      salary?: string;
    }>;
  };
  jobs_info?: string;
}

export interface NetworkingGuidanceItem {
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
}

export interface NetworkingContext {
  company: SavedCompany | null;
  job: InlineJob | null;
  isSpeculative: boolean;
}

export interface ApplicationModalContext {
  companyId: string | null;
  companyName: string;
  jobId: string | null;
  jobTitle: string;
}

interface UsePipelineStateOptions {
  isOpen: boolean;
  embedInPage?: boolean;
  onClose: () => void;
}

interface AppliedActivity {
  job_id: string | null;
}

const getAppliedJobKey = (job: InlineJob): string => job.db_job_id ?? job.id;

export function usePipelineState({ isOpen, embedInPage, onClose }: UsePipelineStateOptions) {
  // Core state
  const [companies, setCompanies] = useState<SavedCompany[]>([]);
  const [loading, setLoading] = useState(false);
  /** False until the first saved-companies request finishes (avoids empty shortlist flash before useEffect runs). */
  const [shortlistDataReady, setShortlistDataReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedIndustry, setSelectedIndustry] = useState('all');

  // Inline jobs state
  const [jobsLoading, setJobsLoading] = useState<string | null>(null);
  const [companyJobs, setCompanyJobs] = useState<Record<string, InlineJob[]>>({});
  const [expandedJobsCompanies, setExpandedJobsCompanies] = useState<Set<string>>(new Set());
  const [appliedJobs, setAppliedJobs] = useState<Set<string>>(new Set());

  // Connect & Engage state
  const [connectEngageLoading, setConnectEngageLoading] = useState(false);
  const [connectEngageError, setConnectEngageError] = useState<string | null>(null);
  const [expandedTips, setExpandedTips] = useState<Set<string>>(new Set());
  const [networkingGuidance, setNetworkingGuidance] = useState<NetworkingGuidanceItem[]>([]);
  const connectEngageCooldown = useRateLimitCooldown();

  // Current context for networking panel
  const [currentNetworkingContext, setCurrentNetworkingContext] = useState<NetworkingContext | null>(null);

  // Email draft state
  const [selectedContactForEmail, setSelectedContactForEmail] = useState<Contact | null>(null);
  const [showClearAllConfirm, setShowClearAllConfirm] = useState(false);
  const [applicationModalContext, setApplicationModalContext] = useState<ApplicationModalContext | null>(null);

  const { session, loading: authLoading } = useAuth();
  const isAuthenticated = !authLoading && Boolean(session?.access_token);
  const toast = useToast();
  const router = useRouter();
  const activeRequestsRef = useRef<Set<AbortController>>(new Set());

  const createTrackedRequest = (): AbortController => {
    const controller = new AbortController();
    activeRequestsRef.current.add(controller);
    return controller;
  };

  const finishTrackedRequest = (controller: AbortController) => {
    activeRequestsRef.current.delete(controller);
  };

  useEffect(() => {
    return () => {
      activeRequestsRef.current.forEach((controller) => controller.abort());
      activeRequestsRef.current.clear();
    };
  }, []);

  const fetchAppliedJobIds = async (signal?: AbortSignal): Promise<Set<string>> => {
    try {
      const data = await apiClient<{ data?: AppliedActivity[] }>(
        '/api/tracking/activities?activity_type=applied',
        { method: 'GET', signal }
      );

      const ids = new Set<string>();
      (data.data || []).forEach((activity) => {
        if (activity.job_id) {
          ids.add(activity.job_id);
        }
      });

      return ids;
    } catch (err) {
      if (isApiAbortError(err)) return new Set();
      debugError('Failed to fetch applied job IDs:', err);
      return new Set();
    }
  };

  // Fetch saved companies from backend
  const fetchSavedCompanies = async (signal?: AbortSignal) => {
    if (!session?.access_token) {
      setError('Please log in to view saved companies');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await apiClient<{ data?: SavedCompany[] }>('/api/companies/saved', {
        method: 'GET',
        signal,
      });
      setCompanies(data.data || []);
      const restoredAppliedJobs = await fetchAppliedJobIds(signal);
      setAppliedJobs(restoredAppliedJobs);
      debugLog('📊 Fetched saved companies:', data.data?.length || 0);
    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Error fetching saved companies:', err);
      setError(err instanceof ApiError ? err.message : 'Failed to fetch saved companies');
    } finally {
      setLoading(false);
      if (!signal?.aborted) {
        setShortlistDataReady(true);
      }
    }
  };

  // Navigation handlers
  const handleSignUp = () => {
    router.push('/auth/signup');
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
        body: JSON.stringify({
          company_name: company.company_data.name,
          chat_id: company.chat_id,
          source: company.source,
          company_id: company.company_id,
        }),
      });

      setCompanies(prev => prev.filter(c => c.id !== companyId));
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
    const controller = createTrackedRequest();

    try {
      const data = await apiClient<CompanyJobsResponse>(`/api/companies/${encodeURIComponent(companyName)}/jobs`, {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({ search_context: searchContext }),
      });
      let jobs: InlineJob[] = [];

      if (data.structured_jobs && data.structured_jobs.jobs) {
        debugLog('🤖 Using LLM-structured job data for:', companyName);
        jobs = data.structured_jobs.jobs.map((job, index) => ({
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
      if (isApiAbortError(err)) return;
      debugError('Error fetching jobs:', err);
      if (err instanceof ApiError && err.status === 401) {
        setError('Authentication failed. Please log out and log back in.');
      } else if (err instanceof ApiError && err.status === 403) {
        setError('Access denied. Please check your permissions.');
      } else {
        setError('Network error while fetching jobs. Please check your connection.');
      }
    } finally {
      finishTrackedRequest(controller);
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

  // Handle status change for a saved company
  const handleStatusChange = async (companyId: string, newStatus: CompanyStatus) => {
    if (!session?.access_token) return;

    const company = companies.find(c => c.id === companyId);
    if (!company) return;

    const oldStatus = company.status;
    debugLog(`📊 Status change: ${company.company_data.name} ${oldStatus} → ${newStatus}`);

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
          applied_at: newStatus === 'applied' && !c.applied_at
            ? new Date().toISOString()
            : c.applied_at,
          rejection_reason: rejection_reason ?? c.rejection_reason,
          rejection_reason_detail: rejection_reason_detail ?? c.rejection_reason_detail,
        }
        : c
    ));

    // Block 1: Status update — blocking, rollback on failure
    try {
      await apiClient(`/api/companies/saved/${companyId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({
          status: newStatus,
          rejection_reason,
          rejection_reason_detail,
        }),
      });
    } catch (err) {
      debugError('Failed to update status:', err);
      setCompanies(prev => prev.map(c =>
        c.id === companyId ? { ...c, status: oldStatus } : c
      ));
      return false;
    }

    // Block 2: Activity log — fire-and-forget, never rolls back UX
    apiClient('/api/tracking/activities', {
      method: 'POST',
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
    }).catch(e => debugError('Activity log failed (non-critical):', e));

    debugLog(`✅ Status updated and activity logged`);
    return true;
  };

  // Fetch networking guidance for a specific job
  const fetchNetworkingGuidanceForJob = async (company: SavedCompany, job: InlineJob) => {
    if (!session?.access_token) return;

    setConnectEngageLoading(true);
    setConnectEngageError(null);
    const controller = createTrackedRequest();

    try {
      const data = await apiClient<NetworkingGuidanceItem | NetworkingGuidanceItem[]>('/api/jobs/connect-engage', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({ shortlisted_job_ids: [job.id] }),
      });
      const guidance = Array.isArray(data) ? data : [data];
      setNetworkingGuidance(guidance);
      debugLog('✅ Fetched networking guidance');
    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Error fetching networking guidance:', err);
      const cooldownSeconds = connectEngageCooldown.handleApiError(err);
      if (cooldownSeconds !== null) {
        const message = connectEngageCooldown.buildToastMessage('networking guidance', cooldownSeconds);
        setConnectEngageError(message);
        toast.warning('Slow down for a moment', message);
      } else if (err instanceof ApiError) {
        const detail = (err.body as Record<string, unknown>)?.detail;
        const errorMsg = typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
            ? (detail as Array<{ msg?: string }>).map((e) => e.msg || JSON.stringify(e)).join(', ')
            : err.message;
        setConnectEngageError(errorMsg);
      } else {
        setConnectEngageError('Failed to fetch networking guidance');
      }
    } finally {
      finishTrackedRequest(controller);
      setConnectEngageLoading(false);
    }
  };

  // Fetch speculative networking guidance (no specific job)
  const fetchSpeculativeNetworkingGuidance = async (company: SavedCompany) => {
    if (!session?.access_token) return;

    setConnectEngageLoading(true);
    setConnectEngageError(null);
    const controller = createTrackedRequest();

    try {
      const data = await apiClient<NetworkingGuidanceItem | NetworkingGuidanceItem[]>('/api/jobs/connect-engage', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({ shortlisted_job_ids: [] }),
      });
      const guidance = Array.isArray(data) ? data : [data];
      setNetworkingGuidance(guidance);
      debugLog('✅ Fetched speculative networking guidance');
    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Error fetching speculative networking guidance:', err);
      const cooldownSeconds = connectEngageCooldown.handleApiError(err);
      if (cooldownSeconds !== null) {
        const message = connectEngageCooldown.buildToastMessage('networking guidance', cooldownSeconds);
        setConnectEngageError(message);
        toast.warning('Slow down for a moment', message);
      } else if (err instanceof ApiError) {
        const detail = (err.body as Record<string, unknown>)?.detail;
        const errorMsg = typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
            ? (detail as Array<{ msg?: string }>).map((e) => e.msg || JSON.stringify(e)).join(', ')
            : err.message;
        setConnectEngageError(errorMsg);
      } else {
        setConnectEngageError('Failed to fetch networking guidance');
      }
    } finally {
      finishTrackedRequest(controller);
      setConnectEngageLoading(false);
    }
  };

  // Handle [Connect First] click
  const handleConnectFirst = async (company: SavedCompany, job: InlineJob) => {
    debugLog('🤝 Connect First clicked:', company.company_data.name, job.title);
    setSelectedContactForEmail(null);
    setCurrentNetworkingContext({ company, job, isSpeculative: false });
    await fetchNetworkingGuidanceForJob(company, job);
  };

  const normalizeJobText = (value?: string | null): string =>
    (value || '').trim().toLowerCase();

  const resolveCanonicalJobContext = async (company: SavedCompany, job: InlineJob) => {
    const fallbackCompanyId = company.company_id || company.company_data.id || job.company_id || null;
    const existingJobs = companyJobs[company.company_data.name] || [];

    const matchJob = (jobs: InlineJob[]) =>
      jobs.find((candidate) => {
        const bySourceUrl =
          normalizeJobText(candidate.source_url) &&
          normalizeJobText(candidate.source_url) === normalizeJobText(job.source_url);
        const byTitle =
          normalizeJobText(candidate.title) === normalizeJobText(job.title);
        return Boolean(bySourceUrl || byTitle);
      }) || null;

    const matchedExistingJob = matchJob(existingJobs);
    if (matchedExistingJob && (matchedExistingJob.db_job_id || matchedExistingJob.id)) {
      return {
        companyId: matchedExistingJob.company_id || fallbackCompanyId,
        jobId: matchedExistingJob.db_job_id || matchedExistingJob.id,
      };
    }

    const controller = createTrackedRequest();
    try {
      const data = await apiClient<CompanyJobsResponse>(`/api/companies/${encodeURIComponent(company.company_data.name)}/jobs`, {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({ search_context: company.search_context }),
      });

      const freshJobs: InlineJob[] = (data.structured_jobs?.jobs || []).map((freshJob, index) => ({
        id: freshJob.id || `${company.company_data.name}-db-${index + 1}`,
        db_job_id: freshJob.id || undefined,
        company_id: freshJob.company_id || fallbackCompanyId || undefined,
        title: freshJob.title || 'Position Available',
        description: freshJob.description || '',
        company: company.company_data.name,
        requirements: freshJob.requirements === null ? '' : (freshJob.requirements || ''),
        location: freshJob.location === null ? '' : (freshJob.location || ''),
        source_url: freshJob.source_url === null ? '' : (freshJob.source_url || freshJob.application_url || ''),
        relevance_reason: freshJob.relevance_reason || '',
        salary: freshJob.salary || '',
      }));

      if (freshJobs.length > 0) {
        setCompanyJobs(prev => ({
          ...prev,
          [company.company_data.name]: freshJobs,
        }));
      }

      const matchedFreshJob = matchJob(freshJobs);
      if (matchedFreshJob && (matchedFreshJob.db_job_id || matchedFreshJob.id)) {
        return {
          companyId: matchedFreshJob.company_id || fallbackCompanyId,
          jobId: matchedFreshJob.db_job_id || matchedFreshJob.id,
        };
      }
    } catch (err) {
      if (isApiAbortError(err)) return {
        companyId: fallbackCompanyId,
        jobId: job.db_job_id || null,
      };
      debugError('Failed to resolve canonical job for application materials:', err);
    } finally {
      finishTrackedRequest(controller);
    }

    return {
      companyId: fallbackCompanyId,
      jobId: job.db_job_id || null,
    };
  };

  // Handle [Apply & Track] click
  const handleApplyTrack = async (company: SavedCompany, job: InlineJob) => {
    debugLog('📝 Apply & Track clicked:', company.company_data.name, job.title);
    const appliedJobKey = getAppliedJobKey(job);

    if (appliedJobs.has(appliedJobKey)) {
      router.push('/app/tracking');
      return;
    }

    if (job.source_url) {
      window.open(job.source_url, '_blank', 'noopener,noreferrer');
    }

    const persisted = await handleStatusChange(company.id, 'applied');
    if (!persisted) {
      setAppliedJobs(prev => {
        const next = new Set(prev);
        next.delete(appliedJobKey);
        return next;
      });
      toast.error('Could not update application status', 'The company was not marked as applied.');
      return;
    }

    setAppliedJobs(prev => new Set([...prev, appliedJobKey]));

    // Fire-and-forget — log the apply action with job context
    apiClient('/api/tracking/activities', {
      method: 'POST',
      body: JSON.stringify({
        activity_type: 'applied',
        company_id: company.company_id || company.company_data.id || null,
        job_id: job.db_job_id || null,
        metadata: {
          company_name: company.company_data.name ?? '',
          job_title: job.title ?? null,
          applied_via: 'external_link',
        },
      }),
    }).catch(e => debugError('Apply activity log failed:', e));

    const { companyId, jobId } = await resolveCanonicalJobContext(company, job);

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

  // Handle [Connect Anyway] click
  const handleConnectAnyway = async (company: SavedCompany) => {
    debugLog('🤝 Connect Anyway clicked:', company.company_data.name);
    setSelectedContactForEmail(null);
    setCurrentNetworkingContext({ company, job: null, isSpeculative: true });
    await fetchSpeculativeNetworkingGuidance(company);
  };

  // Handle [Save for Job Alerts] click
  const handleSaveForAlerts = async (company: SavedCompany) => {
    debugLog('🔔 Save for Alerts clicked:', company.company_data.name);
    toast.info('Alerts enabled', `You'll be notified when new jobs are posted at ${company.company_data.name}`);
  };

  // Clear networking guidance
  const clearNetworkingGuidance = () => {
    setNetworkingGuidance([]);
    setConnectEngageError(null);
    setCurrentNetworkingContext(null);
    setSelectedContactForEmail(null);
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

  // Derived values
  const filteredCompanies = companies.filter(company => {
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

  const industries = [...new Set(companies.map(c => c.company_data.industry || 'Various'))];

  const detailOpen = Boolean(currentNetworkingContext || selectedContactForEmail);

  // Fetch on open — gate UI with shortlistDataReady so the first authenticated paint isn’t an empty grid
  useEffect(() => {
    if (!isOpen) return;
    if (authLoading) return;

    if (!isAuthenticated) {
      setShortlistDataReady(true);
      return;
    }

    setShortlistDataReady(false);
    const controller = new AbortController();
    void fetchSavedCompanies(controller.signal);
    return () => controller.abort();
  }, [isOpen, isAuthenticated, authLoading]);

  const shortlistShowsSkeleton =
    Boolean(session?.access_token) && (!shortlistDataReady || loading);

  return {
    // State
    companies,
    loading,
    shortlistDataReady,
    shortlistShowsSkeleton,
    error,
    searchQuery,
    setSearchQuery,
    selectedIndustry,
    setSelectedIndustry,
    filteredCompanies,
    industries,

    // Jobs
    jobsLoading,
    companyJobs,
    expandedJobsCompanies,
    appliedJobs,

    // Networking
    connectEngageLoading,
    connectEngageError,
    connectEngageCooldownRemaining: connectEngageCooldown.remainingSeconds,
    connectEngageOnCooldown: connectEngageCooldown.isOnCooldown,
    expandedTips,
    networkingGuidance,
    currentNetworkingContext,

    // Email
    selectedContactForEmail,

    // Modals
    showClearAllConfirm,
    setShowClearAllConfirm,
    applicationModalContext,
    setApplicationModalContext,

    // Computed
    detailOpen,

    // Auth
    session,

    // Handlers
    handleSignUp,
    handleExplore,
    deleteCompany,
    fetchSavedCompanies,
    fetchCompanyJobs,
    toggleJobsExpansion,
    openClearAllConfirm,
    handleConfirmClearAll,
    handleStatusChange,
    handleConnectFirst,
    handleApplyTrack,
    handleConnectAnyway,
    handleSaveForAlerts,
    clearNetworkingGuidance,
    handleDraftEmail,
    handleCloseEmailDraft,
    removeNetworkingGuidance,
    toggleTips,
    fetchNetworkingGuidanceForJob,
    fetchSpeculativeNetworkingGuidance,
  };
}
