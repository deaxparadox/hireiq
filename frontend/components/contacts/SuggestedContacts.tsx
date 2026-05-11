// frontend/components/contacts/SuggestedContacts.tsx
// Container component that fetches and displays suggested contacts for a company
// Updated for FIX #3, #4, #5, #6

'use client';

import React, { useState, useEffect } from 'react';
import { Users, ExternalLink, Loader2, RefreshCw, AlertCircle, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import ContactCard, { Contact } from './ContactCard';
import { debugLog, debugError } from '../../lib/debugLog';
import type { MatchQualityPublic } from '@/lib/matchQuality';
import { apiClient, isApiAbortError } from '@/lib/apiClient';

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
  matchQuality: MatchQualityPublic;
  // FIX #4: Job context for Tier A precision
  jobId?: string;
  targetRole?: string;
  targetFunction?: string;
  // FIX #5: User location for external recruiter locality
  userLocation?: string;
  industry?: string;
  isStartup?: boolean;  // Explicit override
  className?: string;
  // Email draft callback
  onDraftEmail?: (contact: Contact) => void;
}

export default function SuggestedContacts({
  companyName,
  companyId,
  companyDomain,
  matchQuality,
  jobId,
  targetRole,
  targetFunction,
  userLocation,
  industry,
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
  const fetchContacts = async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    if (!companyId && !companyName) {
      setLoading(false);
      return;
    }

    try {
      // Build query parameters
      const params = new URLSearchParams({ match_quality: matchQuality });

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

      if (matchQuality === 'explore') {
        if (isStartup !== undefined) {
          params.append('is_startup', String(isStartup));
        }
      }

      // FIX #3: Use company_id as primary lookup, fallback to by-name endpoint
      const endpoint = companyId
        ? `/api/companies/${companyId}/contacts?${params}`
        : `/api/companies/by-name/${encodeURIComponent(companyName)}/contacts?${params}`;

      debugLog('🌐 Fetching from endpoint:', endpoint);

      const wrapped: { data: ContactsApiResponse } = await apiClient(endpoint, {
        method: 'GET',
        signal,
      });

      // TD1-7: Contacts endpoints are wrapped in {data}.
      const data = wrapped.data;
      debugLog('📥 Received contacts:', data.company_name, data.contacts.length, data.contacts.map(c => c.full_name));

      setContacts(data.contacts);
      setSource(data.source);
      setLinkedInSearches(data.linkedin_searches || []);

      if (data.contacts.length === 0 && data.fallback_reason) {
        setError(data.fallback_reason);
      }
    } catch (err) {
      if (isApiAbortError(err)) return;
      debugError('Error fetching contacts:', err);
      setError('Unable to find contacts right now. Try refreshing or use LinkedIn search.');
    } finally {
      setLoading(false);
    }
  };

  // Fetch contacts on mount and when key props change
  useEffect(() => {
    debugLog('🔄 SuggestedContacts useEffect triggered:', { companyId, companyName, companyDomain, matchQuality });

    // CRITICAL: Clear previous contacts immediately when company changes
    // This prevents showing stale contacts from a different company
    setContacts([]);
    setError(null);
    setSource(null);
    setLinkedInSearches([]);

    if (companyName || companyId) {
      const controller = new AbortController();
      debugLog('📞 Fetching contacts for:', companyName, 'domain:', companyDomain);
      void fetchContacts(controller.signal);
      return () => controller.abort();
    }
  }, [companyName, companyId, companyDomain, matchQuality, isStartup]);

  // Open a LinkedIn search in new tab
  const handleLinkedInSearch = (url: string) => {
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  const getMatchQualityDescription = (): string => {
    switch (matchQuality) {
      case 'role_match':
        return 'Recruiters and hiring managers for your target role';
      case 'skills_match':
        return 'Recruiters and potential peers in similar roles';
      case 'explore':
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
        return <span className="text-md text-muted-foreground">(cached)</span>;
      case 'apollo':
        return <span className="text-md text-green-500"></span>;
      case 'linkedin_fallback':
        return <span className="text-md text-primary">(LinkedIn search)</span>;
      default:
        return null;
    }
  };

  return (
    <div className={`bg-card rounded-lg border border-border ${className}`}>
      {/* Header */}
      <div className="px-4 py-3 border-b border-border-light">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-4 h-4 text-foreground" />
            <h3 className="text-sm font-semibold text-foreground">
              Suggested Contacts
            </h3>
            {getSourceBadge()}
          </div>

          {/* Refresh button */}
          <Button
            variant="ghost"
            size="icon"
            onClick={() => {
              void fetchContacts();
            }}
            disabled={loading}
            className="p-1 text-muted-foreground hover:text-secondary-foreground hover:bg-muted rounded transition-colors disabled:opacity-50 h-auto w-auto [&_svg]:size-auto"
            title="Refresh contacts"
            aria-label={loading ? 'Refreshing contacts' : 'Refresh contacts'}
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </Button>
        </div>
        <p className="text-xs text-muted-foreground mt-1">
          {getMatchQualityDescription()}
        </p>
      </div>

      {/* Content */}
      <div className="p-4">
        {/* Loading state */}
        {loading && (
          <div className="flex items-center justify-center py-8 text-muted-foreground">
            <Loader2 className="w-5 h-5 animate-spin mr-2" />
            <span className="text-sm">Finding contacts...</span>
          </div>
        )}

        {/* Empty / error: show API message when present; LinkedIn fallbacks when provided */}
        {!loading && error && contacts.length === 0 && (
          <div className="text-center py-6">
            <AlertCircle className="w-8 h-8 text-muted-foreground mx-auto mb-2" />
            <p className="text-sm text-secondary-foreground mb-1">
              {error}
            </p>
            <p className="text-xs text-muted-foreground mb-4">
              You can refresh above or use LinkedIn search below when available.
            </p>

            {/* FIX #6: Show multiple targeted LinkedIn searches */}
            {linkedInSearches.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground mb-3">
                  Search on LinkedIn instead:
                </p>
                {linkedInSearches.map((search, index) => (
                  <Button
                    key={index}
                    onClick={() => handleLinkedInSearch(search.url)}
                    className="w-full flex items-center justify-center gap-2 px-4 py-2 text-sm font-medium rounded-lg transition-colors bg-primary text-white hover:bg-primary-hover h-auto [&_svg]:size-auto"
                  >
                    <Search className="w-4 h-4" />
                    {search.label}
                  </Button>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Success but zero contacts (no error) — e.g. API returned empty list */}
        {!loading && !error && contacts.length === 0 && (
          <div className="text-center py-6 text-sm text-muted-foreground">
            <p>No contacts returned for this company yet.</p>
            <Button
              type="button"
              variant="link"
              onClick={() => {
                void fetchContacts();
              }}
              className="mt-3 text-xs font-medium text-primary hover:underline h-auto p-0"
            >
              Try again
            </Button>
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
          <div className="mt-4 pt-3 border-t border-border-light">
            <p className="text-xs text-muted-foreground mb-2 text-center">
              Find more contacts:
            </p>
            <div className="flex flex-wrap gap-2 justify-center">
              {linkedInSearches.map((search, index) => (
                <Button
                  key={index}
                  variant="outline"
                  onClick={() => handleLinkedInSearch(search.url)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs rounded-md border transition-colors text-primary border-border h-auto [&_svg]:size-auto"
                  title={search.query}
                >
                  <ExternalLink className="w-3 h-3" />
                  {search.label}
                </Button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
