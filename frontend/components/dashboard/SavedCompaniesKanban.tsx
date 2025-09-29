// frontend/components/dashboard/SavedCompaniesKanban.tsx

import React, { useState, useEffect } from 'react';
import { Building, MapPin, ExternalLink, Plus, Filter, Search } from 'lucide-react';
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
  const [expandedJobsCompany, setExpandedJobsCompany] = useState<string | null>(null);
  const [parsedJobs, setParsedJobs] = useState<Array<{id: string, title: string, description: string, company: string}>>([]);
  const { session } = useAuth();

  // Kanban columns configuration - only interested and shortlist columns
  const columns: KanbanColumn[] = [
    { id: 'interested', title: 'Interested', status: 'interested', color: 'bg-blue-50 border-blue-200', count: 0, companies: [] },
    { id: 'applied', title: 'Shortlist', status: 'applied', color: 'bg-yellow-50 border-yellow-200', count: 0, companies: [] }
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

  // Parse jobs text into structured format
  const parseJobsText = (jobsText: string, companyName: string) => {
    const jobs = [];
    const lines = jobsText.split('\n').filter(line => line.trim());
    
    let currentJob = null;
    let jobId = 1;
    
    for (const line of lines) {
      const trimmedLine = line.trim();
      
      // Check if this line looks like a job title (starts with number, bullet, or job-like keywords)
      if (trimmedLine.match(/^\d+\.?\s/) || 
          trimmedLine.match(/^[•\-\*]\s/) || 
          trimmedLine.toLowerCase().includes('engineer') ||
          trimmedLine.toLowerCase().includes('manager') ||
          trimmedLine.toLowerCase().includes('developer') ||
          trimmedLine.toLowerCase().includes('analyst') ||
          trimmedLine.toLowerCase().includes('specialist')) {
        
        // Save previous job if exists
        if (currentJob && currentJob.title) {
          jobs.push({
            ...currentJob,
            id: `${companyName}-${jobId++}`
          });
        }
        
        // Start new job
        currentJob = {
          title: trimmedLine.replace(/^\d+\.?\s*/, '').replace(/^[•\-\*]\s*/, ''),
          description: '',
          company: companyName
        };
      } else if (currentJob && trimmedLine) {
        // Add to description of current job
        currentJob.description += (currentJob.description ? '\n' : '') + trimmedLine;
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
        title: `Open Positions at ${companyName}`,
        description: jobsText.trim(),
        company: companyName
      });
    }
    
    return jobs;
  };

  // Fetch jobs for a company and expand the panel
  const fetchCompanyJobs = async (company: SavedCompany) => {
    if (!session?.access_token) {
      console.error('❌ No access token available for jobs request');
      return;
    }

    const companyName = company.company_data.name;
    const searchContext = company.search_context;

    console.log('🔍 Fetching jobs for:', companyName);
    console.log('🎯 Search context:', searchContext);
    console.log('🔑 Access token available:', !!session.access_token);
    console.log('🔑 Token preview:', session.access_token.substring(0, 20) + '...');
    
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
        
        // Parse jobs and expand panel
        const jobs = parseJobsText(data.jobs_info, companyName);
        setParsedJobs(jobs);
        setExpandedJobsCompany(companyName);
        
        console.log(`✅ Jobs fetched for ${companyName}:`, jobs.length, 'jobs');
      } else {
        console.error('Failed to fetch jobs');
      }
    } catch (err) {
      console.error('Error fetching jobs:', err);
    } finally {
      setJobsLoading(null);
    }
  };

  // Close jobs panel
  const closeJobsPanel = () => {
    setExpandedJobsCompany(null);
    setParsedJobs([]);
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
    }
  }, [isOpen, session?.access_token]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-white z-[100] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b">
          <div>
            <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
              <Building className="w-6 h-6 text-blue-500" />
              Saved Companies Dashboard
            </h2>
            <p className="text-gray-600 mt-1">
              Track your job application progress across {companies.length} saved companies
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <Plus className="w-5 h-5 rotate-45 text-gray-500" />
          </button>
        </div>

        {/* Filters */}
        <div className="flex items-center gap-4 p-4 border-b bg-gray-50">
          <div className="flex-1 relative">
            <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search companies..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div className="flex items-center gap-2">
            <Filter className="w-4 h-4 text-gray-500" />
            <select
              value={selectedIndustry}
              onChange={(e) => setSelectedIndustry(e.target.value)}
              className="border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="all">All Industries</option>
              {industries.map(industry => (
                <option key={industry} value={industry}>{industry}</option>
              ))}
            </select>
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
            <div className="flex h-full overflow-x-auto gap-4 p-4">
              {/* Interested Column */}
              <div className="flex-shrink-0 w-80">
                {(() => {
                  const interestedColumn = organizedColumns.find(col => col.status === 'interested');
                  if (!interestedColumn) return null;
                  
                  return (
                    <>
                      {/* Column Header */}
                      <div className={`rounded-t-lg border-t border-l border-r p-3 ${interestedColumn.color}`}>
                        <div className="flex items-center justify-between">
                          <h3 className="font-semibold text-gray-800">{interestedColumn.title}</h3>
                          <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
                            {interestedColumn.count}
                          </span>
                        </div>
                      </div>

                      {/* Column Content */}
                      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-60px)] overflow-y-auto p-2">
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
                                {company.source === 'llm' && (
                                  <span className="text-xs bg-purple-100 text-purple-700 px-2 py-1 rounded">
                                    AI Generated
                                  </span>
                                )}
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
                                <p className="text-xs text-gray-600 line-clamp-2 mb-3">
                                  {company.company_data.description}
                                </p>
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

                              {/* Status Change Buttons */}
                              <div className="mt-3 pt-3 border-t border-gray-100">
                                <select
                                  value={company.status}
                                  onChange={(e) => handleStatusChange(company.id, e.target.value)}
                                  className="w-full text-xs border border-gray-300 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-500"
                                >
                                  <option value="interested">Interested</option>
                                  <option value="applied">Shortlist</option>
                                  <option value="delete" className="text-red-600">Delete</option>
                                </select>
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

              {/* Jobs Expansion Panel */}
              {expandedJobsCompany && (
                <div className="flex-shrink-0 w-96 transition-all duration-300 ease-in-out">
                  {/* Panel Header */}
                  <div className="rounded-t-lg border-t border-l border-r p-3 bg-green-50 border-green-200">
                    <div className="flex items-center justify-between">
                      <h3 className="font-semibold text-gray-800">Jobs at {expandedJobsCompany}</h3>
                      <button
                        onClick={closeJobsPanel}
                        className="text-gray-500 hover:text-gray-700 p-1"
                      >
                        <Plus className="w-4 h-4 rotate-45" />
                      </button>
                    </div>
                  </div>

                  {/* Panel Content */}
                  <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-60px)] overflow-y-auto p-2">
                    <div className="space-y-3">
                      {jobsLoading === expandedJobsCompany ? (
                        <div className="flex items-center justify-center py-8">
                          <div className="text-center">
                            <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
                            <p className="text-sm text-gray-600">Loading jobs...</p>
                          </div>
                        </div>
                      ) : (
                        parsedJobs.map(job => (
                          <div
                            key={job.id}
                            className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow cursor-pointer hover:border-blue-300"
                          >
                            <div className="flex items-start justify-between mb-2">
                              <h4 className="font-semibold text-gray-900 text-sm line-clamp-2">
                                {job.title}
                              </h4>
                              <button
                                className="text-xs bg-green-100 text-green-700 px-2 py-1 rounded hover:bg-green-200 ml-2 flex-shrink-0"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  // TODO: Add to shortlist functionality
                                  console.log('Add job to shortlist:', job.id);
                                }}
                              >
                                Shortlist
                              </button>
                            </div>
                            
                            <p className="text-xs text-gray-500 mb-2">
                              {job.company}
                            </p>
                            
                            {job.description && (
                              <p className="text-xs text-gray-600 line-clamp-3">
                                {job.description}
                              </p>
                            )}
                          </div>
                        ))
                      )}
                      
                      {!jobsLoading && parsedJobs.length === 0 && expandedJobsCompany && (
                        <div className="text-center py-8 text-gray-500">
                          <p className="text-sm">No jobs found for {expandedJobsCompany}</p>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* Shortlist Column */}
              <div className={`flex-shrink-0 w-80 transition-all duration-300 ease-in-out ${expandedJobsCompany ? 'transform translate-x-0' : ''}`}>
                {(() => {
                  const shortlistColumn = organizedColumns.find(col => col.status === 'applied');
                  if (!shortlistColumn) return null;
                  
                  return (
                    <>
                      {/* Column Header */}
                      <div className={`rounded-t-lg border-t border-l border-r p-3 ${shortlistColumn.color}`}>
                        <div className="flex items-center justify-between">
                          <h3 className="font-semibold text-gray-800">{shortlistColumn.title}</h3>
                          <span className="bg-white text-gray-600 text-sm px-2 py-1 rounded">
                            {shortlistColumn.count}
                          </span>
                        </div>
                      </div>

                      {/* Column Content */}
                      <div className="border-l border-r border-b rounded-b-lg bg-gray-50 h-[calc(100%-60px)] overflow-y-auto p-2">
                        <div className="space-y-3">
                          {shortlistColumn.companies.map(company => (
                            <div
                              key={company.id}
                              className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow cursor-pointer"
                            >
                              <div className="flex items-start justify-between mb-2">
                                <h4 className="font-semibold text-gray-900 text-sm">
                                  {company.company_data.name}
                                </h4>
                                {company.source === 'llm' && (
                                  <span className="text-xs bg-purple-100 text-purple-700 px-2 py-1 rounded">
                                    AI Generated
                                  </span>
                                )}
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
                                <p className="text-xs text-gray-600 line-clamp-2 mb-3">
                                  {company.company_data.description}
                                </p>
                              )}
                              
                              <div className="flex items-center justify-between">
                                <div className="text-xs text-gray-500">
                                  Saved {new Date(company.saved_at).toLocaleDateString()}
                                </div>
                                
                                <div className="flex items-center gap-2">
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

                              {/* Status Change Buttons */}
                              <div className="mt-3 pt-3 border-t border-gray-100">
                                <select
                                  value={company.status}
                                  onChange={(e) => handleStatusChange(company.id, e.target.value)}
                                  className="w-full text-xs border border-gray-300 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-500"
                                >
                                  <option value="interested">Interested</option>
                                  <option value="applied">Shortlist</option>
                                  <option value="delete" className="text-red-600">Delete</option>
                                </select>
                              </div>
                            </div>
                          ))}
                          
                          {shortlistColumn.companies.length === 0 && (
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
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t bg-gray-50">
          <div className="flex items-center justify-between">
            <div className="text-sm text-gray-600">
              Total: {filteredCompanies.length} companies
              {searchQuery && ` (filtered from ${companies.length})`}
            </div>
            <button
              onClick={fetchSavedCompanies}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm"
            >
              Refresh
            </button>
          </div>
        </div>
    </div>
  );
}