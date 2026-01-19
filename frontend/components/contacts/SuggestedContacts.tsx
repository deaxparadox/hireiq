// frontend/components/contacts/SuggestedContacts.tsx
// Container component that fetches and displays suggested contacts for a company

'use client';

import React, { useState, useEffect } from 'react';
import { Users, ExternalLink, Loader2, RefreshCw, AlertCircle } from 'lucide-react';
import ContactCard, { Contact } from './ContactCard';

interface ContactsApiResponse {
  company_name: string;
  contacts: Contact[];
  source: 'cache' | 'fresh';
  cached_at?: string;
  expires_at?: string;
  linkedin_search_url?: string;
  fallback_reason?: string;
}

interface SuggestedContactsProps {
  companyName: string;
  companyId?: string;
  tier: 'A' | 'B' | 'C';
  className?: string;
}

export default function SuggestedContacts({
  companyName,
  companyId,
  tier,
  className = '',
}: SuggestedContactsProps) {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [linkedInSearchUrl, setLinkedInSearchUrl] = useState<string | null>(null);
  const [source, setSource] = useState<'cache' | 'fresh' | null>(null);

  // Fetch contacts from API
  const fetchContacts = async () => {
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams({
        tier,
        ...(companyId && { company_id: companyId }),
      });

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/companies/${encodeURIComponent(companyName)}/contacts?${params}`,
        {
          method: 'GET',
          credentials: 'include',
          headers: {
            'Content-Type': 'application/json',
          },
        }
      );

      if (!response.ok) {
        throw new Error(`Failed to fetch contacts: ${response.statusText}`);
      }

      const data: ContactsApiResponse = await response.json();

      setContacts(data.contacts);
      setSource(data.source);
      setLinkedInSearchUrl(data.linkedin_search_url || null);

      if (data.contacts.length === 0 && data.fallback_reason) {
        setError(data.fallback_reason);
      }
    } catch (err) {
      console.error('Error fetching contacts:', err);
      setError(err instanceof Error ? err.message : 'Failed to fetch contacts');
    } finally {
      setLoading(false);
    }
  };

  // Fetch contacts on mount
  useEffect(() => {
    if (companyName) {
      fetchContacts();
    }
  }, [companyName, tier]);

  // Open LinkedIn search in new tab
  const handleLinkedInSearch = () => {
    if (linkedInSearchUrl) {
      window.open(linkedInSearchUrl, '_blank', 'noopener,noreferrer');
    }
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

  return (
    <div className={`bg-white rounded-lg border border-gray-200 ${className}`}>
      {/* Header */}
      <div className="px-4 py-3 border-b border-gray-100">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-4 h-4 text-purple-600" />
            <h3 className="text-sm font-semibold text-gray-900">
              Suggested Contacts
            </h3>
            {source === 'cache' && (
              <span className="text-xs text-gray-400">(cached)</span>
            )}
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

        {/* Error state with fallback */}
        {!loading && error && contacts.length === 0 && (
          <div className="text-center py-6">
            <AlertCircle className="w-8 h-8 text-gray-300 mx-auto mb-2" />
            <p className="text-sm text-gray-500 mb-4">
              No cached contacts available
            </p>

            {linkedInSearchUrl && (
              <button
                onClick={handleLinkedInSearch}
                className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition-colors"
              >
                <ExternalLink className="w-4 h-4" />
                Search on LinkedIn
              </button>
            )}
          </div>
        )}

        {/* Contacts list */}
        {!loading && contacts.length > 0 && (
          <div className="space-y-3">
            {contacts.map((contact) => (
              <ContactCard key={contact.id} contact={contact} />
            ))}
          </div>
        )}

        {/* LinkedIn search fallback (always show if available, even with contacts) */}
        {!loading && linkedInSearchUrl && contacts.length > 0 && (
          <div className="mt-4 pt-3 border-t border-gray-100">
            <button
              onClick={handleLinkedInSearch}
              className="w-full flex items-center justify-center gap-2 py-2 text-sm text-blue-600 hover:text-blue-700 hover:bg-blue-50 rounded-md transition-colors"
            >
              <ExternalLink className="w-4 h-4" />
              Find more contacts on LinkedIn
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
