// frontend/components/dashboard/SavedCompaniesKanban.tsx
// Parent component - orchestrates state and delegates rendering to child components

import React, { useState, useEffect } from 'react';
import { Building, Plus, Filter, Search } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import KanbanCompanyList from './KanbanCompanyList';
import KanbanJobsPanel from './KanbanJobsPanel';
import KanbanShortlistPanel from './KanbanShortlistPanel';
import KanbanNetworkingPanel from './KanbanNetworkingPanel';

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
    employee_count?: string;
    founded?: number;
    match_reasons?: string[];
    positioning_advice?: string[];
    relevance_score?: number;
    source?: string;
  };
  chat_id: string;
  search_context: {
    query: string;
    intent: string;
    origin?: 'chat' | 'matches';
    filters?: any;
  };
  status: 'interested' | 'applied' | 'interviewing' | 'offer' | 'rejected';
  source: 'db' | 'llm';
  saved_at: string;
  status_updated_at: string;
}

interface KanbanColumn {
  id: string;
  title: string;
  status: string;
  color: string;
  count: number;
  companies: SavedCompany[];
}

interface SavedCompaniesKanbanProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function SavedCompaniesKanban({ isOpen, onClose }: SavedCompaniesKanbanProps) {
  const [companies, setCompanies] = useState<SavedCompany[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedIndustry, setSelectedIndustry] = useState('all');
  const [jobsLoading, setJobsLoading] = useState<string | null>(null);
  const [jobsData, setJobsData] = useState<Record<string, string>>({});
  const [companyCareerPages, setCompanyCareerPages] = useState<Record<string, string>>({});
  const [expandedJobsCompany, setExpandedJobsCompany] = useState<string | null>(null);
  const [parsedJobs, setParsedJobs] = useState<Array<{id: string, title: string, description: string, company: string, requirements?: string, location?: string, stable_job_url?: string, application_url?: string, relevance_reason?: string}>>([]);
  const [expandedJobDescriptions, setExpandedJobDescriptions] = useState<Set<string>>(new Set());
  const [expandedShortlistDescriptions, setExpandedShortlistDescriptions] = useState<Set<string>>(new Set());
  const [expandedCompanyDescriptions, setExpandedCompanyDescriptions] = useState<Set<string>>(new Set());
  const [shortlistedJobs, setShortlistedJobs] = useState<Array<{id: string, title: string, description: string, company: string, requirements?: string, location?: string, stable_job_url?: string, application_url?: string, relevance_reason?: string, shortlist_id?: string}>>([]);
  const [shortlistLoading, setShortlistLoading] = useState(false);
  const [shortlistError, setShortlistError] = useState<string | null>(null);

  // Connect & Engage state variables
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

  const { session } = useAuth();

  // Kanban columns configuration
  const columns: KanbanColumn[] = [
    { id: 'interested', title: 'Interested', status: 'interested', color: 'bg-blue-50 border-blue-200', count: 0, companies: [] },
    { id: 'shortlist', title: 'Shortlist', status: 'shortlist', color: 'bg-green-50 border-green-200', count: 0, companies: [] },
    { id: 'connect-engage', title: 'Connect & Engage', status: 'connect-engage', color: 'bg-purple-50 border-purple-200', count: 0, companies: [] }
  ];

  // Fetch saved companies from backend
  const fetchSavedCompanies = async () => {
    if (!session?.access_token) {
      setError('Please log in to view saved companies');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await fetch('http://localhost:8000/api/companies/saved', {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        setCompanies(data.companies || []);
        console.log('📊 Fetched saved companies:', data.companies?.length || 0);
      } else {
        const errorData = await response.json();
        setError(errorData.detail || 'Failed to fetch saved companies');
      }
    } catch (err) {
      console.error('Error fetching saved companies:', err);
      setError('Failed to fetch saved companies');
    } finally {
      setLoading(false);
    }
  };

  // Update company status
  const updateCompanyStatus = async (companyId: string, newStatus: string) => {
    if (!session?.access_token) return;

    try {
      const response = await fetch(`http://localhost:8000/api/companies/saved/${companyId}/status`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ status: newStatus })
      });

      if (response.ok) {
        setCompanies(prev => prev.map(company =>
          company.id === companyId
            ? { ...company, status: newStatus as any, status_updated_at: new Date().toISOString() }
            : company
        ));
        console.log(`✅ Updated company status to ${newStatus}`);
      } else {
        console.error('Failed to update company status');
      }
    } catch (err) {
      console.error('Error updating company status:', err);
    }
  };

  // Delete company from saved list
  const deleteCompany = async (companyId: string) => {
    if (!session?.access_token) return;

    const company = companies.find(c => c.id === companyId);
    if (!company) {
      console.error('Company not found for deletion');
      return;
    }

    try {
      const response = await fetch('http://localhost:8000/api/companies/saved/remove', {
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
        console.log(`✅ Deleted company "${company.company_data.name}" from saved list`);
      } else {
        const errorData = await response.json();
        console.error('Failed to delete company:', errorData.detail || 'Unknown error');
      }
    } catch (err) {
      console.error('Error deleting company:', err);
    }
  };

  // Handle status/delete change
  const handleStatusChange = (companyId: string, value: string) => {
    if (value === 'delete') {
      if (window.confirm('Are you sure you want to delete this company from your saved list?')) {
        deleteCompany(companyId);
      }
    } else {
      updateCompanyStatus(companyId, value);
    }
  };

  // Parse jobs text into structured format
  const parseJobsText = (jobsText: string, companyName: string) => {
    const jobs = [];
    const lines = jobsText.split('\n').filter(line => line.trim());

    let currentJob = null;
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
            id: `${companyName}-${jobId++}`
          });
        }

        const cleanTitle = trimmedLine
          .replace(/^\d+\.\s*/, '')
          .replace(/^[•\-\*]\s*/, '')
          .replace(/^#+\s*/, '')
          .trim();

        currentJob = {
          title: cleanTitle,
          description: '',
          company: companyName
        };
      } else if (currentJob && trimmedLine) {
        currentJob.description += (currentJob.description ? '\n' : '') + trimmedLine;
      } else if (!currentJob && trimmedLine) {
        currentJob = {
          title: `Open Position at ${companyName}`,
          description: trimmedLine,
          company: companyName
        };
      }
    }

    if (currentJob && currentJob.title) {
      jobs.push({
        ...currentJob,
        id: `${companyName}-${jobId}`
      });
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

  // Fetch jobs for a company
  const fetchCompanyJobs = async (company: SavedCompany) => {
    if (!session) {
      console.error('❌ No session available');
      setError('Authentication required. Please log in to view jobs.');
      return;
    }

    if (!session.access_token) {
      console.error('❌ No access token in session');
      setError('Authentication token missing. Please try logging out and back in.');
      return;
    }

    const companyName = company.company_data.name;
    const searchContext = company.search_context;

    console.log('🔍 Fetching jobs for:', companyName);
    setJobsLoading(companyName);

    try {
      const response = await fetch(`http://localhost:8000/api/companies/${encodeURIComponent(companyName)}/jobs`, {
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

        setJobsData(prev => ({
          ...prev,
          [companyName]: data.jobs_info
        }));

        let jobs = [];

        if (data.structured_jobs && data.structured_jobs.jobs) {
          console.log('🤖 Using LLM-structured job data for:', companyName);

          if (data.structured_jobs.company_info?.career_page) {
            setCompanyCareerPages(prev => ({
              ...prev,
              [companyName]: data.structured_jobs.company_info.career_page
            }));
          }

          jobs = data.structured_jobs.jobs.map((job: any, index: number) => ({
            id: `${companyName}-llm-${index + 1}`,
            title: job.title || 'Position Available',
            description: job.description || '',
            company: companyName,
            requirements: job.requirements === null ? '' : (job.requirements || ''),
            location: job.location === null ? '' : (job.location || ''),
            stable_job_url: job.stable_job_url === null ? '' : (job.stable_job_url || job.application_url || ''),
            relevance_reason: job.relevance_reason || ''
          }));
        } else {
          console.log('📝 Falling back to manual parsing for:', companyName);
          jobs = parseJobsText(data.jobs_info, companyName);
        }

        setParsedJobs(jobs);
        setExpandedJobsCompany(companyName);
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
      console.error('Error fetching jobs:', err);
      setError('Network error while fetching jobs. Please check your connection.');
    } finally {
      setJobsLoading(null);
    }
  };

  // Close jobs panel
  const closeJobsPanel = () => {
    setExpandedJobsCompany(null);
    setParsedJobs([]);
    setExpandedJobDescriptions(new Set());
  };

  // Toggle job description expansion
  const toggleJobDescription = (jobId: string) => {
    setExpandedJobDescriptions(prev => {
      const newSet = new Set(prev);
      if (newSet.has(jobId)) {
        newSet.delete(jobId);
      } else {
        newSet.add(jobId);
      }
      return newSet;
    });
  };

  // Toggle shortlist job description expansion
  const toggleShortlistDescription = (jobId: string) => {
    setExpandedShortlistDescriptions(prev => {
      const newSet = new Set(prev);
      if (newSet.has(jobId)) {
        newSet.delete(jobId);
      } else {
        newSet.add(jobId);
      }
      return newSet;
    });
  };

  // Toggle company description expansion
  const toggleCompanyDescription = (companyId: string) => {
    setExpandedCompanyDescriptions(prev => {
      const newSet = new Set(prev);
      if (newSet.has(companyId)) {
        newSet.delete(companyId);
      } else {
        newSet.add(companyId);
      }
      return newSet;
    });
  };

  // Fetch shortlisted jobs from database
  const fetchShortlistedJobs = async () => {
    if (!session?.access_token) {
      console.log('❌ No access token for shortlist fetch');
      return;
    }

    setShortlistLoading(true);
    setShortlistError(null);

    try {
      const response = await fetch('http://localhost:8000/api/jobs/shortlist', {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        setShortlistedJobs(data.shortlisted_jobs || []);
        console.log('✅ Fetched shortlisted jobs:', data.shortlisted_jobs?.length || 0);
      } else {
        const errorData = await response.json();
        setShortlistError(errorData.detail || 'Failed to fetch shortlisted jobs');
      }
    } catch (err) {
      console.error('Error fetching shortlisted jobs:', err);
      setShortlistError('Failed to fetch shortlisted jobs');
    } finally {
      setShortlistLoading(false);
    }
  };

  // Add job to shortlist
  const addJobToShortlist = async (job: {
    id: string;
    title: string;
    description: string;
    company: string;
    requirements?: string;
    location?: string;
    stable_job_url?: string;
    relevance_reason?: string;
  }) => {
    if (!session?.access_token) {
      console.error('No access token available for shortlist add');
      return;
    }

    const isAlreadyShortlisted = shortlistedJobs.some(shortlistedJob => shortlistedJob.id === job.id);

    if (isAlreadyShortlisted) {
      console.log('📌 Job already in shortlist:', job.title);
      return;
    }

    const sourceCompany = companies.find(company =>
      expandedJobsCompany === company.company_data.name
    );

    if (!sourceCompany) {
      console.error('Could not find source company for job context');
      return;
    }

    try {
      const shortlistRequest = {
        job_id: job.id,
        job_data: {
          title: job.title,
          description: job.description,
          company: job.company,
          requirements: job.requirements || '',
          location: job.location || '',
          stable_job_url: job.stable_job_url || '',
          relevance_reason: job.relevance_reason || ''
        },
        company_name: job.company,
        company_id: sourceCompany.company_id || null,
        chat_id: sourceCompany.chat_id,
        search_context: sourceCompany.search_context,
        source: sourceCompany.source
      };

      const response = await fetch('http://localhost:8000/api/jobs/shortlist', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(shortlistRequest)
      });

      if (response.ok) {
        const result = await response.json();
        const jobWithId = { ...job, shortlist_id: result.shortlist_id };
        setShortlistedJobs(prev => [...prev, jobWithId]);
        console.log('✅ Added job to persistent shortlist:', job.title);
      } else {
        const errorData = await response.json();
        if (response.status === 409) {
          console.log('📌 Job already in database shortlist:', job.title);
          fetchShortlistedJobs();
        } else {
          console.error('Failed to add job to shortlist:', errorData.detail);
        }
      }
    } catch (err) {
      console.error('Error adding job to shortlist:', err);
    }
  };

  // Remove job from shortlist
  const removeJobFromShortlist = async (jobId: string) => {
    if (!session?.access_token) {
      console.error('No access token available for shortlist remove');
      return;
    }

    try {
      const response = await fetch(`http://localhost:8000/api/jobs/shortlist/${encodeURIComponent(jobId)}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        setShortlistedJobs(prev => prev.filter(job => job.id !== jobId));
        console.log('✅ Removed job from persistent shortlist:', jobId);
      } else {
        const errorData = await response.json();
        console.error('Failed to remove job from shortlist:', errorData.detail);

        if (response.status === 404) {
          setShortlistedJobs(prev => prev.filter(job => job.id !== jobId));
        }
      }
    } catch (err) {
      console.error('Error removing job from shortlist:', err);
    }
  };

  // Clear all shortlisted jobs
  const clearAllShortlistedJobs = async () => {
    if (!session?.access_token) {
      console.error('No access token available for shortlist clear');
      return;
    }

    try {
      const response = await fetch('http://localhost:8000/api/jobs/shortlist', {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ action: 'clear_all' })
      });

      if (response.ok) {
        const result = await response.json();
        setShortlistedJobs([]);
        console.log('✅ Cleared all shortlisted jobs:', result.deleted_count, 'jobs removed');
      } else {
        const errorData = await response.json();
        console.error('Error: Failed to clear shortlisted jobs:', errorData.detail);
      }
    } catch (err) {
      console.error('Error clearing shortlisted jobs:', err);
    }
  };

  // Fetch networking guidance
  const fetchNetworkingGuidance = async () => {
    if (!session?.access_token) {
      console.error('No access token available for networking guidance');
      return;
    }

    if (shortlistedJobs.length === 0) {
      console.log('No shortlisted jobs to generate networking guidance for');
      setNetworkingGuidance([]);
      return;
    }

    setConnectEngageLoading(true);
    setConnectEngageError(null);

    try {
      console.log('🔗 Fetching networking guidance for', shortlistedJobs.length, 'shortlisted jobs');
      const shortlistedJobIds = shortlistedJobs.map(job => job.id);

      const response = await fetch('http://localhost:8000/api/jobs/connect-engage', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          shortlisted_job_ids: shortlistedJobIds
        })
      });

      if (response.ok) {
        const data = await response.json();
        setNetworkingGuidance(data);
        console.log('✅ Fetched networking guidance for', data.length, 'jobs');
      } else {
        const errorData = await response.json();
        setConnectEngageError(errorData.detail || 'Failed to fetch networking guidance');
      }
    } catch (err) {
      console.error('Error fetching networking guidance:', err);
      setConnectEngageError('Failed to fetch networking guidance');
    } finally {
      setConnectEngageLoading(false);
    }
  };

  // Clear networking guidance
  const clearNetworkingGuidance = () => {
    setNetworkingGuidance([]);
    setConnectEngageError(null);
  };

  // Clear jobs panel
  const clearJobsPanel = () => {
    setParsedJobs([]);
    setExpandedJobsCompany(null);
    setExpandedJobDescriptions(new Set());
  };

  // Clear all interested companies
  const clearAllInterestedCompanies = async () => {
    if (!session?.access_token) {
      console.error('No access token available for clearing interested companies');
      return;
    }

    try {
      const interestedCompanies = companies.filter(company => company.status === 'interested');

      const promises = interestedCompanies.map(company =>
        fetch(`http://localhost:8000/api/companies/${encodeURIComponent(company.company_data.name)}/status`, {
          method: 'PUT',
          headers: {
            'Authorization': `Bearer ${session.access_token}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({ status: null })
        })
      );

      await Promise.all(promises);
      await fetchSavedCompanies();

    } catch (error) {
      console.error('Error clearing interested companies:', error);
      setError('Failed to clear interested companies. Please try again.');
    }
  };

  // Remove individual networking guidance item
  const removeNetworkingGuidance = (jobId: string) => {
    setNetworkingGuidance(prev => prev.filter(guidance => guidance.job_id !== jobId));
  };

  // Toggle tips visibility
  const toggleTips = (jobId: string) => {
    const newExpandedTips = new Set(expandedTips);
    if (newExpandedTips.has(jobId)) {
      newExpandedTips.delete(jobId);
    } else {
      newExpandedTips.add(jobId);
    }
    setExpandedTips(newExpandedTips);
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

  // Organize companies by status
  const organizedColumns = columns.map(column => ({
    ...column,
    companies: filteredCompanies.filter(company => company.status === column.status),
    count: filteredCompanies.filter(company => company.status === column.status).length
  }));

  // Get unique industries for filter
  const industries = [...new Set(companies.map(c => c.company_data.industry))];

  // Get interested companies for the company list
  const interestedCompanies = filteredCompanies.filter(company => company.status === 'interested');

  useEffect(() => {
    if (isOpen) {
      fetchSavedCompanies();
      fetchShortlistedJobs();
    }
  }, [isOpen, session?.access_token]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col">
      {/* Compact Header */}
      <div className="border-b bg-white">
        {/* Title Row */}
        <div className="flex items-center justify-between px-4 pt-4 pb-2">
          <h2 className="text-xl font-bold text-gray-900 flex items-center gap-2">
            <Building className="w-5 h-5 text-blue-500" />
            Saved Companies Dashboard
          </h2>
          <button
            onClick={onClose}
            className="p-1.5 hover:bg-gray-100 rounded-md transition-colors"
          >
            <Plus className="w-4 h-4 rotate-45 text-gray-500" />
          </button>
        </div>

        {/* Controls Row */}
        <div className="flex items-center gap-3 px-4 pb-3">
          <div className="flex-1 relative">
            <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search companies..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-1.5 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm"
            />
          </div>
          <div className="flex items-center gap-2">
            <Filter className="w-4 h-4 text-gray-500" />
            <select
              value={selectedIndustry}
              onChange={(e) => setSelectedIndustry(e.target.value)}
              className="border border-gray-300 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm"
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

      {/* Kanban Board */}
      <div className="flex-1 overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
              <p className="text-gray-600">Loading saved companies...</p>
            </div>
          </div>
        ) : error ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <p className="text-red-600 mb-4">{error}</p>
              <button
                onClick={fetchSavedCompanies}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                Retry
              </button>
            </div>
          </div>
        ) : (
          <div className="flex h-full gap-4 p-4">
            {/* Left: Interested Column */}
            <KanbanCompanyList
              companies={interestedCompanies}
              expandedCompanyDescriptions={expandedCompanyDescriptions}
              jobsLoading={jobsLoading}
              onDeleteCompany={deleteCompany}
              onViewJobs={fetchCompanyJobs}
              onToggleDescription={toggleCompanyDescription}
              onClearAll={clearAllInterestedCompanies}
            />

            {/* Center: Jobs Panel */}
            <KanbanJobsPanel
              expandedJobsCompany={expandedJobsCompany}
              parsedJobs={parsedJobs}
              jobsLoading={jobsLoading}
              expandedJobDescriptions={expandedJobDescriptions}
              shortlistedJobs={shortlistedJobs}
              companyCareerPages={companyCareerPages}
              onToggleDescription={toggleJobDescription}
              onAddToShortlist={addJobToShortlist}
              onClose={closeJobsPanel}
              onClear={clearJobsPanel}
            />

            {/* Right: Shortlist Column */}
            <KanbanShortlistPanel
              shortlistedJobs={shortlistedJobs}
              shortlistLoading={shortlistLoading}
              shortlistError={shortlistError}
              expandedShortlistDescriptions={expandedShortlistDescriptions}
              companyCareerPages={companyCareerPages}
              onToggleDescription={toggleShortlistDescription}
              onRemove={removeJobFromShortlist}
              onClearAll={clearAllShortlistedJobs}
              onRetry={fetchShortlistedJobs}
            />

            {/* Far Right: Connect & Engage Column */}
            <KanbanNetworkingPanel
              networkingGuidance={networkingGuidance}
              connectEngageLoading={connectEngageLoading}
              connectEngageError={connectEngageError}
              expandedTips={expandedTips}
              shortlistedJobsCount={shortlistedJobs.length}
              onToggleTips={toggleTips}
              onRemove={removeNetworkingGuidance}
              onClearAll={clearNetworkingGuidance}
              onGenerate={fetchNetworkingGuidance}
              onRetry={fetchNetworkingGuidance}
            />
          </div>
        )}
      </div>
    </div>
  );
}
