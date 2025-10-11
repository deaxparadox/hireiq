// frontend/components/dashboard/SavedCompaniesKanban.tsx

import React, { useState, useEffect } from 'react';
import { Building, MapPin, ExternalLink, Plus, Filter, Search, Bookmark, Users, Briefcase, Heart } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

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
    relevance_score?: number;
    source?: string;
  };
  chat_id: string;
  search_context: {
    query: string;
    intent: string;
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
  const [expandedTips, setExpandedTips] = useState<Set<string>>(new Set()); // Track which job tips are expanded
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

  // Kanban columns configuration - interested, shortlist, and connect & engage columns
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
        // Update local state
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

    // Find the company to get required data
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
        // Remove from local state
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
      // Confirm deletion
      if (window.confirm('Are you sure you want to delete this company from your saved list?')) {
        deleteCompany(companyId);
      }
    } else {
      updateCompanyStatus(companyId, value);
    }
  };

  // Parse jobs text into structured format with better job title detection
  const parseJobsText = (jobsText: string, companyName: string) => {
    const jobs = [];
    const lines = jobsText.split('\n').filter(line => line.trim());
    
    let currentJob = null;
    let jobId = 1;
    
    for (const line of lines) {
      const trimmedLine = line.trim();
      
      // Enhanced job title detection - more strict criteria
      const isJobTitle = (
        // Numbered list items (1. Software Engineer, 2. Product Manager)
        trimmedLine.match(/^\d+\.\s+[A-Z]/) ||
        // Bullet points with job titles (• Senior Developer, - Data Scientist)
        trimmedLine.match(/^[•\-\*]\s+[A-Z]/) ||
        // Lines that start with common job title patterns
        trimmedLine.match(/^(Senior|Junior|Lead|Principal|Staff|Director|Manager|Head of|VP of|Chief)\s+/) ||
        // Common job title endings
        trimmedLine.match(/(Engineer|Developer|Manager|Analyst|Specialist|Coordinator|Associate|Intern)\s*$/i)
      );
      
      if (isJobTitle && trimmedLine.length < 100) { // Job titles shouldn't be too long
        // Save previous job if exists
        if (currentJob && currentJob.title) {
          jobs.push({
            ...currentJob,
            id: `${companyName}-${jobId++}`
          });
        }
        
        // Start new job with cleaned title
        const cleanTitle = trimmedLine
          .replace(/^\d+\.\s*/, '') // Remove numbering
          .replace(/^[•\-\*]\s*/, '') // Remove bullets
          .replace(/^#+\s*/, '') // Remove markdown headers
          .trim();
        
        currentJob = {
          title: cleanTitle,
          description: '',
          company: companyName
        };
      } else if (currentJob && trimmedLine) {
        // Add to description of current job
        currentJob.description += (currentJob.description ? '\n' : '') + trimmedLine;
      } else if (!currentJob && trimmedLine) {
        // If no job detected yet, start a general job
        currentJob = {
          title: `Open Position at ${companyName}`,
          description: trimmedLine,
          company: companyName
        };
      }
    }
    
    // Add the last job
    if (currentJob && currentJob.title) {
      jobs.push({
        ...currentJob,
        id: `${companyName}-${jobId}`
      });
    }
    
    // If no structured jobs found, create a single job from the entire text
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

  // Fetch jobs for a company and expand the panel
  const fetchCompanyJobs = async (company: SavedCompany) => {
    // Enhanced authentication debugging
    if (!session) {
      console.error('❌ No session available');
      setError('Authentication required. Please log in to view jobs.');
      return;
    }

    if (!session.access_token) {
      console.error('❌ No access token in session');
      console.log('🔍 Session structure:', Object.keys(session));
      setError('Authentication token missing. Please try logging out and back in.');
      return;
    }

    const companyName = company.company_data.name;
    const searchContext = company.search_context;

    console.log('🔍 Fetching jobs for:', companyName);
    console.log('🎯 Search context:', searchContext);
    console.log('🔑 Access token available:', !!session.access_token);
    console.log('🔑 Token preview:', session.access_token.substring(0, 20) + '...');
    console.log('🔍 Session user:', session.user?.email);
    console.log('🔍 Token expires at:', session.expires_at);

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
        
        // 🔍 FRONTEND AUDIT: Log complete response
        console.log('\n' + '='.repeat(80));
        console.log(`🔍 FRONTEND AUDIT: API Response for ${companyName}`);
        console.log('='.repeat(80));
        console.log('📝 Complete API Response:', data);
        console.log('📊 Response Keys:', Object.keys(data));
        console.log('🏗️ Structured Jobs Available:', !!data.structured_jobs);
        if (data.structured_jobs) {
          console.log('📄 Structured Jobs Content:', data.structured_jobs);
        }
        console.log('📝 Raw Jobs Info Length:', data.jobs_info?.length || 0);
        console.log('='.repeat(80) + '\n');
        
        setJobsData(prev => ({
          ...prev,
          [companyName]: data.jobs_info
        }));
        
        // Try to use structured jobs from LLM first, fallback to manual parsing
        let jobs = [];
        
        if (data.structured_jobs && data.structured_jobs.jobs) {
          console.log('🤖 Using LLM-structured job data for:', companyName);

          // Log search status for debugging
          if (data.structured_jobs.company_info?.search_status) {
            console.log('📊 Search status:', data.structured_jobs.company_info.search_status);
          }

          // Store company career page for fallback use
          if (data.structured_jobs.company_info?.career_page) {
            setCompanyCareerPages(prev => ({
              ...prev,
              [companyName]: data.structured_jobs.company_info.career_page
            }));
            console.log('💼 Stored career page for', companyName, ':', data.structured_jobs.company_info.career_page);
          }

          // Convert LLM structured data to our format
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
          
          console.log(`✅ LLM-structured jobs for ${companyName}:`, jobs.length, 'jobs');
        } else {
          console.log('📝 Falling back to manual parsing for:', companyName);
          // Fallback to manual parsing
          jobs = parseJobsText(data.jobs_info, companyName);
          console.log(`✅ Manually parsed jobs for ${companyName}:`, jobs.length, 'jobs');
        }
        
        setParsedJobs(jobs);
        setExpandedJobsCompany(companyName);
      } else {
        console.error('Failed to fetch jobs');

        // Handle authentication errors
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
        console.error('Error: Failed to fetch shortlisted jobs:', errorData.detail);
      }
    } catch (err) {
      console.error('Error fetching shortlisted jobs:', err);
      setShortlistError('Failed to fetch shortlisted jobs');
    } finally {
      setShortlistLoading(false);
    }
  };

  // Add job to shortlist with database persistence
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

    // Check if job is already shortlisted
    const isAlreadyShortlisted = shortlistedJobs.some(shortlistedJob => shortlistedJob.id === job.id);
    
    if (isAlreadyShortlisted) {
      console.log('📌 Job already in shortlist:', job.title);
      return;
    }

    // Find the company that contains this job for context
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
        // Add to local state with shortlist_id from database
        const jobWithId = { ...job, shortlist_id: result.shortlist_id };
        setShortlistedJobs(prev => [...prev, jobWithId]);
        console.log('✅ Added job to persistent shortlist:', job.title, 'at', job.company);
      } else {
        const errorData = await response.json();
        if (response.status === 409) {
          console.log('📌 Job already in database shortlist:', job.title);
          // Refresh from database to sync state
          fetchShortlistedJobs();
        } else {
          console.error('Failed to add job to shortlist:', errorData.detail);
        }
      }
    } catch (err) {
      console.error('Error adding job to shortlist:', err);
    }
  };

  // Remove job from shortlist with database persistence
  const removeJobFromShortlist = async (jobId: string) => {
    if (!session?.access_token) {
      console.error('No access token available for shortlist remove');
      return;
    }

    console.log(`🔍 Attempting to remove job from shortlist:`, {
      jobId,
      encodedJobId: encodeURIComponent(jobId),
      hasToken: !!session?.access_token
    });

    try {
      const response = await fetch(`http://localhost:8000/api/jobs/shortlist/${encodeURIComponent(jobId)}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        // Remove from local state
        setShortlistedJobs(prev => prev.filter(job => job.id !== jobId));
        console.log('✅ Removed job from persistent shortlist:', jobId);
      } else {
        const errorData = await response.json();
        console.error('Failed to remove job from shortlist:', errorData.detail);

        // Handle specific error cases
        if (response.status === 404) {
          console.warn('⚠️ Job not found in shortlist, removing from local state anyway');
          // Remove from local state since it's not in the backend anyway
          setShortlistedJobs(prev => prev.filter(job => job.id !== jobId));
        } else if (response.status === 401) {
          console.error('❌ Authentication error - user may need to log in again');
          // Could trigger a re-authentication flow here
        } else {
          console.error(`❌ Server error (${response.status}):`, errorData.detail);
        }
      }
    } catch (err) {
      console.error('Error removing job from shortlist:', err);
      // For network errors, don't remove from local state
      // User can try again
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

  // Fetch networking guidance for shortlisted jobs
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

      // Extract job IDs from shortlisted jobs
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
        console.error('Error: Failed to fetch networking guidance:', errorData.detail);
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

      // Update each company status to null/default to effectively remove them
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

      // Refresh the companies list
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

  // Toggle tips visibility for a specific job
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
              {/* Left: Interested Column - Always Visible */}
              <div className="flex-shrink-0 w-80">
                {(() => {
                  const interestedColumn = organizedColumns.find(col => col.status === 'interested');
                  if (!interestedColumn) return null;
                  
                  return (
                    <>
                      {/* Column Header */}
                      <div className={`rounded-t-lg border-t border-l border-r p-3 min-h-[56px] ${interestedColumn.color}`}>
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Heart className="w-4 h-4 text-blue-600" />
                            <h3 className="font-semibold text-gray-800">{interestedColumn.title}</h3>
                          </div>
                          <div className="flex items-center gap-2">
                            {interestedColumn.count > 0 && (
                              <button
                                onClick={clearAllInterestedCompanies}
                                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                                title="Clear all interested companies"
                              >
                                Clear All
                              </button>
                            )}
                            <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
                              {interestedColumn.count}
                            </span>
                          </div>
                        </div>
                      </div>

                      {/* Column Content */}
                      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
                        <div className="space-y-3">
                          {interestedColumn.companies.map(company => (
                            <div
                              key={company.id}
                              className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow cursor-pointer"
                            >
                              <div className="flex items-start justify-between mb-2">
                                <h4 className="font-semibold text-gray-900 text-sm">
                                  {company.company_data.name}
                                </h4>
                                <div className="flex items-center gap-2">
                                  {company.source === 'llm' && (
                                    <span className="text-xs bg-purple-100 text-purple-700 px-2 py-1 rounded">
                                      AI Generated
                                    </span>
                                  )}
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      deleteCompany(company.id);
                                    }}
                                    className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded hover:bg-red-50 flex-shrink-0"
                                    title="Remove from interested"
                                  >
                                    ✕ Remove
                                  </button>
                                </div>
                              </div>
                              
                              <p className="text-xs text-gray-600 mb-2">
                                {company.company_data.industry}
                              </p>
                              
                              {company.company_data.location && (
                                <div className="flex items-center gap-1 text-xs text-gray-500 mb-2">
                                  <MapPin className="w-3 h-3" />
                                  {company.company_data.location}
                                </div>
                              )}
                              
                              {company.company_data.description && (
                                <div className="mb-3">
                                  <p className={`text-xs text-gray-600 ${
                                    expandedCompanyDescriptions.has(company.id) ? '' : 'line-clamp-2'
                                  }`}>
                                    {company.company_data.description}
                                  </p>
                                  {company.company_data.description.length > 150 && (
                                    <button
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        toggleCompanyDescription(company.id);
                                      }}
                                      className="text-xs text-blue-600 hover:text-blue-700 mt-1"
                                    >
                                      {expandedCompanyDescriptions.has(company.id) ? 'Show less' : 'Show more'}
                                    </button>
                                  )}
                                </div>
                              )}
                              
                              <div className="flex items-center justify-between">
                                <div className="text-xs text-gray-500">
                                  Saved {new Date(company.saved_at).toLocaleDateString()}
                                </div>
                                
                                <div className="flex items-center gap-2">
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      fetchCompanyJobs(company);
                                    }}
                                    disabled={jobsLoading === company.company_data.name}
                                    className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded hover:bg-blue-200 disabled:opacity-50"
                                  >
                                    {jobsLoading === company.company_data.name ? 'Loading...' : 'View Jobs'}
                                  </button>
                                  
                                  {company.company_data.website && (
                                    <a
                                      href={company.company_data.website}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="text-blue-600 hover:text-blue-700"
                                      onClick={(e) => e.stopPropagation()}
                                    >
                                      <ExternalLink className="w-3 h-3" />
                                    </a>
                                  )}
                                </div>
                              </div>

                            </div>
                          ))}
                          
                          {interestedColumn.companies.length === 0 && (
                            <div className="text-center py-8 text-gray-500">
                              <p className="text-sm">No companies in this stage</p>
                            </div>
                          )}
                        </div>
                      </div>
                    </>
                  );
                })()
                }
              </div>

              {/* Center: Jobs Panel - Expands to fill available space */}
              <div className="flex-1 mx-4">
                {/* Always show Jobs header */}
                <div className="rounded-t-lg border-t border-l border-r p-3 min-h-[56px] bg-orange-50 border-orange-200">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Briefcase className="w-4 h-4 text-orange-600" />
                      <h3 className="font-semibold text-gray-800">
                        {expandedJobsCompany ? `Jobs at ${expandedJobsCompany}` : 'Jobs'}
                      </h3>
                    </div>
                    <div className="flex items-center gap-2">
                      {expandedJobsCompany && parsedJobs.length > 0 && (
                        <button
                          onClick={clearJobsPanel}
                          className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                          title="Clear all jobs"
                        >
                          Clear All
                        </button>
                      )}
                      {expandedJobsCompany && (
                        <button
                          onClick={closeJobsPanel}
                          className="text-gray-500 hover:text-gray-700 p-1"
                        >
                          <Plus className="w-4 h-4 rotate-45" />
                        </button>
                      )}
                    </div>
                  </div>
                </div>

                {expandedJobsCompany ? (
                  <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
                    <div className="space-y-3">
                      {jobsLoading === expandedJobsCompany ? (
                        <div className="flex items-center justify-center py-8">
                          <div className="text-center">
                            <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                            <p className="text-sm text-gray-600">Loading jobs...</p>
                          </div>
                        </div>
                      ) : (
                        parsedJobs.map(job => {
                          const isExpanded = expandedJobDescriptions.has(job.id);
                          const hasLongDescription = job.description && job.description.length > 150;
                          
                          return (
                            <div
                              key={job.id}
                              className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow hover:border-blue-300"
                            >
                              {/* Job Header */}
                              <div className="flex items-start justify-between mb-3">
                                <div className="flex-1 mr-2">
                                  <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">
                                    {job.title}
                                  </h4>
                                  <p className="text-xs text-gray-500 font-medium">
                                    {job.company}
                                  </p>
                                </div>
                                {(() => {
                                  const isShortlisted = shortlistedJobs.some(shortlistedJob => shortlistedJob.id === job.id);
                                  return (
                                    <button
                                      className={`text-xs px-3 py-1.5 rounded-md transition-colors font-medium flex-shrink-0 ${
                                        isShortlisted 
                                          ? 'bg-gray-100 text-gray-500 cursor-not-allowed' 
                                          : 'bg-green-100 text-green-700 hover:bg-green-200'
                                      }`}
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        if (!isShortlisted) {
                                          addJobToShortlist(job);
                                        }
                                      }}
                                      disabled={isShortlisted}
                                    >
                                      {isShortlisted ? '✓ Shortlisted' : '+ Shortlist'}
                                    </button>
                                  );
                                })()}
                              </div>
                              
                              {/* Job Details */}
                              {(job.description || job.requirements || job.location || job.relevance_reason) && (
                                <div className="border-t border-gray-100 pt-3 space-y-2">
                                  
                                  {/* Location */}
                                  {job.location && (
                                    <div className="flex items-center gap-1 text-xs text-gray-500">
                                      <MapPin className="w-3 h-3" />
                                      <span className="font-medium">{job.location}</span>
                                    </div>
                                  )}
                                  
                                  {/* Relevance Reason (from LLM) */}
                                  {job.relevance_reason && (
                                    <div className="bg-blue-50 border border-blue-200 rounded-md p-2">
                                      <div className="text-xs font-medium text-blue-700 mb-1">Why this matches your search:</div>
                                      <div className="text-xs text-blue-600">{job.relevance_reason}</div>
                                    </div>
                                  )}
                                  
                                  {/* Job Description */}
                                  {job.description && (
                                    <div>
                                      <div className="text-xs font-medium text-gray-700 mb-1">Description:</div>
                                      <div 
                                        className={`text-xs text-gray-600 leading-relaxed ${
                                          isExpanded || !hasLongDescription 
                                            ? '' 
                                            : 'line-clamp-3'
                                        }`}
                                      >
                                        {job.description}
                                      </div>
                                    </div>
                                  )}
                                  
                                  {/* Requirements */}
                                  {job.requirements && (
                                    <div>
                                      <div className="text-xs font-medium text-gray-700 mb-1">Requirements:</div>
                                      <div className="text-xs text-gray-600 leading-relaxed">
                                        {job.requirements}
                                      </div>
                                    </div>
                                  )}

                                  {/* Job URL with stability-prioritized fallback logic */}
                                  <div>
                                    {(() => {
                                      console.log(`🔍 DEBUG JOBS: Checking career page for ${job.company}:`, companyCareerPages[job.company]);
                                      console.log('🔍 DEBUG JOBS: All career pages:', companyCareerPages);
                                      console.log('🔍 DEBUG JOBS: Job URLs:', {
                                        stable_job_url: job.stable_job_url,
                                        application_url: job.application_url
                                      });
                                      return null;
                                    })()}
                                    {companyCareerPages[job.company] ? (
                                      <a
                                        href={companyCareerPages[job.company]}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 text-xs text-blue-600 hover:text-blue-700 font-medium"
                                        onClick={(e) => e.stopPropagation()}
                                        title="Browse all jobs at company career page"
                                      >
                                        <ExternalLink className="w-3 h-3" />
                                        View {job.company} Careers
                                      </a>
                                    ) : (job.stable_job_url || job.application_url) ? (
                                      <a
                                        href={job.stable_job_url || job.application_url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 text-xs text-blue-500 hover:text-blue-600 font-medium"
                                        onClick={(e) => e.stopPropagation()}
                                        title="View specific job posting (may be unstable)"
                                      >
                                        <ExternalLink className="w-3 h-3" />
                                        View Specific Posting
                                      </a>
                                    ) : (
                                      <a
                                        href={`https://www.google.com/search?q=${encodeURIComponent(`${job.title} ${job.company} jobs`)}`}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 text-xs text-gray-600 hover:text-gray-700 font-medium"
                                        onClick={(e) => e.stopPropagation()}
                                        title="Search for this job on Google"
                                      >
                                        <Search className="w-3 h-3" />
                                        Search Jobs at {job.company}
                                      </a>
                                    )}
                                  </div>
                                  
                                  {/* Show More/Less Button (only for long descriptions) */}
                                  {hasLongDescription && job.description && (
                                    <button
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        toggleJobDescription(job.id);
                                      }}
                                      className="text-xs text-blue-600 hover:text-blue-700 font-medium flex items-center"
                                    >
                                      {isExpanded ? (
                                        <>
                                          <span>Show Less</span>
                                          <span className="ml-1">↑</span>
                                        </>
                                      ) : (
                                        <>
                                          <span>Show More</span>
                                          <span className="ml-1">↓</span>
                                        </>
                                      )}
                                    </button>
                                  )}
                                </div>
                              )}
                            </div>
                          );
                        })
                      )}

                      {!jobsLoading && parsedJobs.length === 0 && expandedJobsCompany && (
                        <div className="text-center py-8 text-gray-500">
                          <p className="text-sm">No jobs found for {expandedJobsCompany}</p>
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
                    <div className="pt-20">
                      <div className="text-center text-gray-500">
                        <div className="text-4xl mb-4">👔</div>
                        <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">Select a Company</h4>
                        <p className="text-xs text-gray-500 font-medium">Click "View Jobs" on any company to see available positions</p>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Right: Shortlist Column - Always Visible */}
              <div className="flex-shrink-0 w-80">
                {(() => {
                  const shortlistColumn = organizedColumns.find(col => col.status === 'shortlist');
                  if (!shortlistColumn) return null;

                  return (
                    <>
                      {/* Column Header */}
                      <div className={`rounded-t-lg border-t border-l border-r p-3 min-h-[56px] ${shortlistColumn.color}`}>
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Bookmark className="w-4 h-4 text-green-600" />
                            <h3 className="font-semibold text-gray-800">{shortlistColumn.title}</h3>
                          </div>
                          <div className="flex items-center gap-2">
                            {shortlistedJobs.length > 0 && (
                              <button
                                onClick={clearAllShortlistedJobs}
                                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                                title="Clear all shortlisted jobs"
                              >
                                Clear All
                              </button>
                            )}
                            <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
                              {shortlistedJobs.length}
                            </span>
                          </div>
                        </div>
                      </div>

                      {/* Column Content */}
                      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
                        <div className="space-y-3">
                          {shortlistLoading ? (
                            <div className="flex items-center justify-center py-8">
                              <div className="text-center">
                                <div className="w-6 h-6 border-2 border-green-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                                <p className="text-sm text-gray-600">Loading shortlist...</p>
                              </div>
                            </div>
                          ) : shortlistError ? (
                            <div className="text-center py-8 text-red-500">
                              <p className="text-sm">{shortlistError}</p>
                              <button
                                onClick={fetchShortlistedJobs}
                                className="text-xs text-blue-600 hover:text-blue-700 mt-2"
                              >
                                Retry
                              </button>
                            </div>
                          ) : (
                            shortlistedJobs.map(job => {
                              const isExpanded = expandedShortlistDescriptions.has(job.id);
                              const hasLongDescription = job.description && job.description.length > 150;
                              
                              return (
                            <div
                              key={job.id}
                              className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow hover:border-green-300"
                            >
                              {/* Job Header */}
                              <div className="flex items-start justify-between mb-3">
                                <div className="flex-1 mr-2">
                                  <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">
                                    {job.title}
                                  </h4>
                                  <p className="text-xs text-gray-500 font-medium">
                                    {job.company}
                                  </p>
                                </div>
                                <button
                                  onClick={() => {
                                    removeJobFromShortlist(job.id);
                                  }}
                                  className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded hover:bg-red-50 flex-shrink-0"
                                  title="Remove from shortlist"
                                >
                                  ✕ Remove
                                </button>
                              </div>
                              
                              {/* Job Details */}
                              {(job.description || job.requirements || job.location || job.relevance_reason || job.stable_job_url) && (
                                <div className="border-t border-gray-100 pt-3 space-y-2">
                                  
                                  {/* Location */}
                                  {job.location && (
                                    <div className="flex items-center gap-1 text-xs text-gray-500">
                                      <MapPin className="w-3 h-3" />
                                      <span className="font-medium">{job.location}</span>
                                    </div>
                                  )}
                                  
                                  {/* Relevance Reason (from LLM) */}
                                  {job.relevance_reason && (
                                    <div className="bg-green-50 border border-green-200 rounded-md p-2">
                                      <div className="text-xs font-medium text-green-700 mb-1">Why shortlisted:</div>
                                      <div className="text-xs text-green-600">{job.relevance_reason}</div>
                                    </div>
                                  )}
                                  
                                  {/* Job Description */}
                                  {job.description && (
                                    <div>
                                      <div className="text-xs font-medium text-gray-700 mb-1">Description:</div>
                                      <div 
                                        className={`text-xs text-gray-600 leading-relaxed ${
                                          isExpanded || !hasLongDescription 
                                            ? '' 
                                            : 'line-clamp-3'
                                        }`}
                                      >
                                        {job.description}
                                      </div>
                                    </div>
                                  )}
                                  
                                  {/* Requirements */}
                                  {job.requirements && (
                                    <div>
                                      <div className="text-xs font-medium text-gray-700 mb-1">Requirements:</div>
                                      <div className="text-xs text-gray-600 leading-relaxed line-clamp-2">
                                        {job.requirements}
                                      </div>
                                    </div>
                                  )}
                                  {/* Job URL with stability-prioritized fallback logic */}
                                  <div>
                                    {(() => {
                                      console.log(`🔍 DEBUG SHORTLIST: Checking career page for ${job.company}:`, companyCareerPages[job.company]);
                                      console.log('🔍 DEBUG SHORTLIST: All career pages:', companyCareerPages);
                                      console.log('🔍 DEBUG SHORTLIST: Job URLs:', {
                                        stable_job_url: job.stable_job_url,
                                        application_url: job.application_url
                                      });
                                      return null;
                                    })()}
                                    {companyCareerPages[job.company] ? (
                                      <a
                                        href={companyCareerPages[job.company]}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 text-xs text-green-600 hover:text-green-700 font-medium"
                                        onClick={(e) => e.stopPropagation()}
                                        title="Browse all jobs at company career page"
                                      >
                                        <ExternalLink className="w-3 h-3" />
                                        View {job.company} Careers
                                      </a>
                                    ) : (job.stable_job_url || job.application_url) ? (
                                      <a
                                        href={job.stable_job_url || job.application_url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 text-xs text-green-500 hover:text-green-600 font-medium"
                                        onClick={(e) => e.stopPropagation()}
                                        title="View specific job posting (may be unstable)"
                                      >
                                        <ExternalLink className="w-3 h-3" />
                                        View Specific Posting
                                      </a>
                                    ) : (
                                      <a
                                        href={`https://www.google.com/search?q=${encodeURIComponent(`${job.title} ${job.company} jobs`)}`}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="inline-flex items-center gap-1 text-xs text-gray-600 hover:text-gray-700 font-medium"
                                        onClick={(e) => e.stopPropagation()}
                                        title="Search for this job on Google"
                                      >
                                        <Search className="w-3 h-3" />
                                        Search Jobs at {job.company}
                                      </a>
                                    )}
                                  </div>
                                  
                                  {/* Show More/Less Button (only for long descriptions) */}
                                  {hasLongDescription && job.description && (
                                    <button
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        toggleShortlistDescription(job.id);
                                      }}
                                      className="text-xs text-green-600 hover:text-green-700 font-medium flex items-center"
                                    >
                                      {isExpanded ? (
                                        <>
                                          <span>Show Less</span>
                                          <span className="ml-1">↑</span>
                                        </>
                                      ) : (
                                        <>
                                          <span>Show More</span>
                                          <span className="ml-1">↓</span>
                                        </>
                                      )}
                                    </button>
                                  )}
                                </div>
                              )}
                            </div>
                          );
                        })
                          )}
                          
                          {!shortlistLoading && !shortlistError && shortlistedJobs.length === 0 && (
                            <div className="pt-20">
                              <div className="text-center text-gray-500">
                                <div className="text-4xl mb-4">📋</div>
                                <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">No jobs shortlisted yet</h4>
                                <p className="text-xs text-gray-500 font-medium">Click "Shortlist" on jobs you're interested in</p>
                                <p className="text-xs mt-1 text-green-600">💡 Jobs persist across sessions like a shopping cart</p>
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    </>
                  );
                })()}
              </div>

              {/* Far Right: Connect & Engage Column - Always Visible */}
              <div className="flex-shrink-0 w-80">
                {(() => {
                  const connectEngageColumn = organizedColumns.find(col => col.status === 'connect-engage');
                  if (!connectEngageColumn) return null;

                  return (
                    <>
                      {/* Column Header */}
                      <div className={`rounded-t-lg border-t border-l border-r p-3 min-h-[56px] ${connectEngageColumn.color}`}>
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Users className="w-4 h-4 text-purple-600" />
                            <h3 className="font-semibold text-gray-800">{connectEngageColumn.title}</h3>
                          </div>
                          <div className="flex items-center gap-2">
                            {networkingGuidance.length > 0 && (
                              <button
                                onClick={clearNetworkingGuidance}
                                className="text-xs text-red-600 hover:text-red-700 px-2 py-1 border border-red-300 rounded hover:bg-red-50"
                                title="Clear networking guidance"
                              >
                                Clear All
                              </button>
                            )}
                            <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
                              {networkingGuidance.length}
                            </span>
                          </div>
                        </div>
                      </div>

                      {/* Column Content */}
                      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-56px)] overflow-y-auto p-2">
                        <div className="space-y-3">
                          {connectEngageLoading ? (
                            <div className="flex items-center justify-center py-8">
                              <div className="text-center">
                                <div className="w-6 h-6 border-2 border-purple-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                                <p className="text-sm text-gray-600">Generating networking guidance...</p>
                              </div>
                            </div>
                          ) : connectEngageError ? (
                            <div className="text-center py-8 text-red-500">
                              <p className="text-sm">{connectEngageError}</p>
                              <button
                                onClick={fetchNetworkingGuidance}
                                className="text-xs text-blue-600 hover:text-blue-700 mt-2"
                              >
                                Retry
                              </button>
                            </div>
                          ) : networkingGuidance.length > 0 ? (
                            networkingGuidance.map(guidance => (
                              <div
                                key={guidance.job_id}
                                className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow hover:border-purple-300"
                              >
                                {/* Job Header */}
                                <div className="flex items-start justify-between mb-3">
                                  <div className="flex-1 mr-2">
                                    <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">
                                      {guidance.job_title}
                                    </h4>
                                    <p className="text-xs text-gray-500 font-medium">
                                      {guidance.company} • {guidance.industry}
                                    </p>
                                  </div>
                                  <button
                                    onClick={() => {
                                      removeNetworkingGuidance(guidance.job_id);
                                    }}
                                    className="text-xs text-red-600 hover:text-red-700 px-2 py-1 rounded hover:bg-red-50 flex-shrink-0"
                                    title="Remove from networking guidance"
                                  >
                                    ✕ Remove
                                  </button>
                                </div>

                                {/* Networking Guidance Content */}
                                <div className="border-t border-gray-100 pt-3 space-y-3">
                                  {/* Target Connections Section */}
                                  {guidance.networking_guidance.target_connections && guidance.networking_guidance.target_connections.length > 0 && (
                                    <div>
                                      <div className="text-xs font-medium text-green-700 mb-1">🎯 Target Connections:</div>
                                      <div className="space-y-1">
                                        {guidance.networking_guidance.target_connections.map((connection, index) => (
                                          <div key={index} className="text-xs text-gray-700 bg-green-50 px-2 py-1 rounded leading-relaxed">
                                            {connection}
                                          </div>
                                        ))}
                                      </div>
                                    </div>
                                  )}

                                  {/* Dutch Recruiters Section */}
                                  {guidance.networking_guidance.target_roles.length > 0 && (
                                    <div>
                                      <div className="text-xs font-medium text-purple-700 mb-1">🇳🇱 Dutch Recruiters:</div>
                                      <div className="space-y-1">
                                        {guidance.networking_guidance.target_roles.map((recruiter, index) => (
                                          <div key={index} className="text-xs text-gray-700 bg-purple-50 px-2 py-1 rounded leading-relaxed">
                                            {recruiter}
                                          </div>
                                        ))}
                                      </div>
                                    </div>
                                  )}

                                  {/* Upcoming Events Section - Concise Format */}
                                  {guidance.networking_guidance.industry_events.length > 0 && (
                                    <div>
                                      <div className="text-xs font-medium text-blue-700 mb-1">📅 Upcoming Events:</div>
                                      <div className="space-y-1">
                                        {guidance.networking_guidance.industry_events.map((event, index) => (
                                          <div key={index} className="text-xs text-gray-700 bg-blue-50 px-2 py-1 rounded leading-relaxed">
                                            {event}
                                          </div>
                                        ))}
                                      </div>
                                    </div>
                                  )}

                                  {/* Collapsible Tips Section */}
                                  {guidance.networking_guidance.connection_strategies.length > 0 && (
                                    <div>
                                      <button
                                        onClick={() => toggleTips(guidance.job_id)}
                                        className="flex items-center justify-between w-full text-xs font-medium text-gray-700 hover:text-purple-700 py-1"
                                      >
                                        <span>💡 Tips</span>
                                        <span className="text-xs">
                                          {expandedTips.has(guidance.job_id) ? '▼' : '▶'}
                                        </span>
                                      </button>
                                      {expandedTips.has(guidance.job_id) && (
                                        <div className="space-y-1 mt-1">
                                          {guidance.networking_guidance.connection_strategies.map((tip, index) => (
                                            <div key={index} className="text-xs text-gray-600 bg-gray-50 px-2 py-1 rounded leading-relaxed">
                                              • {tip}
                                            </div>
                                          ))}
                                        </div>
                                      )}
                                    </div>
                                  )}
                                </div>
                              </div>
                            ))
                          ) : shortlistedJobs.length > 0 ? (
                            <div className="pt-20">
                              <div className="text-center text-gray-500">
                                <div className="text-4xl mb-4">🔗</div>
                                <p className="text-lg font-medium mb-2">Ready to Connect</p>
                                <p className="text-sm mb-4">Click "Generate" to get networking guidance for your {shortlistedJobs.length} shortlisted job{shortlistedJobs.length !== 1 ? 's' : ''}</p>
                                <button
                                  onClick={fetchNetworkingGuidance}
                                  disabled={connectEngageLoading}
                                  className="text-sm bg-purple-100 text-purple-700 px-4 py-2 rounded-md hover:bg-purple-200 disabled:opacity-50 font-medium transition-colors"
                                >
                                  {connectEngageLoading ? 'Generating...' : 'Generate Networking Guidance'}
                                </button>
                              </div>
                            </div>
                          ) : (
                            <div className="pt-20">
                              <div className="text-center text-gray-500">
                                <div className="text-4xl mb-4">🔗</div>
                                <h4 className="font-bold text-gray-900 text-sm mb-1 leading-tight">Connect & Engage</h4>
                                <p className="text-xs text-gray-500 font-medium">Shortlist some jobs first to get networking guidance</p>
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    </>
                  );
                })()}
              </div>

            </div>
          )}
        </div>

    </div>
  );
}