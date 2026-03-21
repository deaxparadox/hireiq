// frontend/components/contacts/SuggestedContacts.tsx
// Container component that fetches and displays suggested contacts for a company
// Updated for FIX #3, #4, #5, #6

'use client';

import React, { useState, useEffect } from 'react';
import { Users, ExternalLink, Loader2, RefreshCw, AlertCircle, Search } from 'lucide-react';
import ContactCard, { Contact } from './ContactCard';
import { debugLog, debugError } from '../../lib/debugLog';
import { API_URL } from '@/lib/config';
import { getAuthHeaders } from '@/lib/authHeaders';

// LinkedIn Boolean search from the API
interface LinkedInSearch {
  contact_type: string;
  label: string;
  query: string;
  url: string;
}

// Updated API response to match backend changes
interface ContactsApiResponse {
  company_name: string;
  company_id?: string;  // FIX #3
  contacts: Contact[];
  source: 'cache' | 'apollo' | 'linkedin_fallback';
  cached_at?: string;
  expires_at?: string;
  linkedin_searches?: LinkedInSearch[];  // FIX #6: Multiple targeted searches
  fallback_reason?: string;
}

interface SuggestedContactsProps {
  companyName: string;
  companyId?: string;  // FIX #3: Primary lookup key
  companyDomain?: string;  // More reliable for Apollo search
  tier: 'A' | 'B' | 'C';
  // FIX #4: Job context for Tier A precision
  jobId?: string;
  targetRole?: string;
  targetFunction?: string;
  // FIX #5: User location for external recruiter locality
  userLocation?: string;
  industry?: string;
  // Tier C startup detection - determines founder vs dept_head contacts
  employeeCount?: number;
  isStartup?: boolean;  // Explicit override
  className?: string;
  // Email draft callback
  onDraftEmail?: (contact: Contact) => void;
}

export default function SuggestedContacts({
  companyName,
  companyId,
  companyDomain,
  tier,
  jobId,
  targetRole,
  targetFunction,
  userLocation,
  industry,
  employeeCount,
  isStartup,
  className = '',
  onDraftEmail,
}: SuggestedContactsProps) {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [linkedInSearches, setLinkedInSearches] = useState<LinkedInSearch[]>([]);
  const [source, setSource] = useState<'cache' | 'apollo' | 'linkedin_fallback' | null>(null);

  // Fetch contacts from API
  const fetchContacts = async () => {
    setLoading(true);
    setError(null);
    if (!companyId && !companyName) {
      setLoading(false);
      return;
    }

    try {
      // Build query parameters
      const params = new URLSearchParams({ tier });

      // FIX #4: Add job context
      if (jobId) params.append('job_id', jobId);
      if (targetRole) params.append('target_role', targetRole);
      if (targetFunction) params.append('target_function', targetFunction);

      // FIX #5: Add user location
      if (userLocation) params.append('user_location', userLocation);
      if (industry) params.append('industry', industry);

      // Add company info
      if (companyName) params.append('company_name', companyName);
      if (companyDomain) params.append('company_domain', companyDomain);

      // Tier C startup detection - determines founder vs dept_head contacts
      if (tier === 'C') {
        if (isStartup !== undefined) {
          params.append('is_startup', String(isStartup));
        }
        if (employeeCount !== undefined) {
          params.append('employee_count', String(employeeCount));
        }
      }

      // FIX #3: Use company_id as primary lookup, fallback to by-name endpoint
      const apiBase = API_URL;
      const endpoint = companyId
        ? `${apiBase}/api/companies/${companyId}/contacts?${params}`
        : `${apiBase}/api/companies/by-name/${encodeURIComponent(companyName)}/contacts?${params}`;

      debugLog('🌐 Fetching from endpoint:', endpoint);

      const response = await fetch(endpoint, {
        method: 'GET',
        headers: getAuthHeaders(),
      });

      if (!response.ok) {
        throw new Error(`Failed to fetch contacts: ${response.statusText}`);
      }

      const data: ContactsApiResponse = await response.json();

      debugLog('📥 Received contacts:', data.company_name, data.contacts.length, data.contacts.map(c => c.full_name));

      setContacts(data.contacts);
      setSource(data.source);
      setLinkedInSearches(data.linkedin_searches || []);

      if (data.contacts.length === 0 && data.fallback_reason) {
        setError(data.fallback_reason);
      }
    } catch (err) {
      debugError('Error fetching contacts:', err);
      setError(err instanceof Error ? err.message : 'Failed to fetch contacts');
    } finally {
      setLoading(false);
    }
  };

  // Fetch contacts on mount and when key props change
  useEffect(() => {
    debugLog('🔄 SuggestedContacts useEffect triggered:', { companyId, companyName, companyDomain, tier });

    // CRITICAL: Clear previous contacts immediately when company changes
    // This prevents showing stale contacts from a different company
    setContacts([]);
    setError(null);
    setSource(null);
    setLinkedInSearches([]);

    if (companyName || companyId) {
      debugLog('📞 Fetching contacts for:', companyName, 'domain:', companyDomain);
      fetchContacts();
    }
    // Re-fetch if tier or startup status changes (affects contact types returned)
  }, [companyName, companyId, companyDomain, tier, isStartup, employeeCount]);

  // Open a LinkedIn search in new tab
  const handleLinkedInSearch = (url: string) => {
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  // Get tier-specific description
  const getTierDescription = (): string => {
    switch (tier) {
      case 'A':
        return 'Recruiters and hiring managers for your target role';
      case 'B':
        return 'Recruiters and potential peers in similar roles';
      case 'C':
        return 'Key decision makers to explore opportunities';
      default:
        return 'Suggested contacts';
    }
  };

  // Get source badge
  const getSourceBadge = () => {
    if (!source) return null;
    switch (source) {
      case 'cache':
        return <span className="text-xs text-gray-400">(cached)</span>;
      case 'apollo':
        return <span className="text-xs text-green-500">(fresh)</span>;
      case 'linkedin_fallback':
        return <span className="text-xs text-[var(--color-accent)]">(LinkedIn search)</span>;
      default:
        return null;
    }
  };

  return (
    <div className={`bg-white rounded-lg border border-gray-200 ${className}`}>
      {/* Header */}
      <div className="px-4 py-3 border-b border-gray-100">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-4 h-4" style={{ color: 'var(--color-text-primary)' }} />
            <h3 className="text-sm font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              Suggested Contacts
            </h3>
            {getSourceBadge()}
          </div>

          {/* Refresh button */}
          <button
            onClick={fetchContacts}
            disabled={loading}
            className="p-1 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded transition-colors disabled:opacity-50"
            title="Refresh contacts"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
        <p className="text-xs text-gray-500 mt-1">
          {getTierDescription()}
        </p>
      </div>

      {/* Content */}
      <div className="p-4">
        {/* Loading state */}
        {loading && (
          <div className="flex items-center justify-center py-8 text-gray-500">
            <Loader2 className="w-5 h-5 animate-spin mr-2" />
            <span className="text-sm">Finding contacts...</span>
          </div>
        )}

        {/* Empty / error: show API message when present; LinkedIn fallbacks when provided */}
        {!loading && error && contacts.length === 0 && (
          <div className="text-center py-6">
            <AlertCircle className="w-8 h-8 text-gray-300 mx-auto mb-2" />
            <p className="text-sm text-gray-600 mb-1">
              {error}
            </p>
            <p className="text-xs text-gray-400 mb-4">
              You can refresh above or use LinkedIn search below when available.
            </p>

            {/* FIX #6: Show multiple targeted LinkedIn searches */}
            {linkedInSearches.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs text-gray-400 mb-3">
                  Search on LinkedIn instead:
                </p>
                {linkedInSearches.map((search, index) => (
                  <button
                    key={index}
                    onClick={() => handleLinkedInSearch(search.url)}
                    className="w-full flex items-center justify-center gap-2 px-4 py-2 text-sm font-medium rounded-lg transition-colors"
                    style={{ backgroundColor: 'var(--color-accent)', color: '#ffffff' }}
                  >
                    <Search className="w-4 h-4" style={{ color: '#ffffff' }} />
                    {search.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Success but zero contacts (no error) — e.g. API returned empty list */}
        {!loading && !error && contacts.length === 0 && (
          <div className="text-center py-6 text-sm text-gray-500">
            <p>No contacts returned for this company yet.</p>
            <button
              type="button"
              onClick={fetchContacts}
              className="mt-3 text-xs font-medium text-[var(--color-accent)] hover:underline"
            >
              Try again
            </button>
          </div>
        )}

        {/* Contacts list */}
        {!loading && contacts.length > 0 && (
          <div className="space-y-3">
            {contacts.map((contact) => (
              <ContactCard
                key={contact.id}
                contact={contact}
                onDraftEmail={onDraftEmail}
              />
            ))}
          </div>
        )}

        {/* LinkedIn search options (show even with contacts for additional searching) */}
        {!loading && linkedInSearches.length > 0 && contacts.length > 0 && (
          <div className="mt-4 pt-3 border-t border-gray-100">
            <p className="text-xs text-gray-400 mb-2 text-center">
              Find more contacts:
            </p>
            <div className="flex flex-wrap gap-2 justify-center">
              {linkedInSearches.map((search, index) => (
                <button
                  key={index}
                  onClick={() => handleLinkedInSearch(search.url)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs rounded-md border transition-colors"
                  style={{ color: 'var(--color-accent)', borderColor: 'var(--color-border)' }}
                  title={search.query}
                >
                  <ExternalLink className="w-3 h-3" />
                  {search.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
