// frontend/components/contacts/ContactCard.tsx
// Individual contact card for Connect & Engage panel

'use client';

import React, { useState } from 'react';
import { Linkedin, Copy, CheckCircle, User, ExternalLink, Mail } from 'lucide-react';
import { debugError } from '../../lib/debugLog';
import { Button } from '@/components/ui/button';

// Contact types from the API
export interface Contact {
  id: string;
  full_name: string;
  first_name?: string;
  last_name?: string;
  current_title?: string;
  headline?: string;
  linkedin_url?: string;
  email?: string;  // Contact's email if available from enrichment
  contact_type: string;
  contact_type_label: string;
  relevance_reason?: string;
  why_them?: string;  // UX label from Perplexity feedback
  seniority?: string;
}

interface ContactCardProps {
  contact: Contact;
  className?: string;
  onDraftEmail?: (contact: Contact) => void;
}

// Get badge color based on contact type
function getContactTypeBadgeColor(contactType: string): string {
  switch (contactType) {
    case 'internal_recruiter':
      return 'bg-blue-100 text-blue-800 border-blue-200';
    case 'hiring_manager':
      return 'bg-purple-100 text-purple-800 border-purple-200';
    case 'peer':
      return 'bg-green-100 text-green-800 border-green-200';
    case 'dept_head':
      return 'bg-orange-100 text-orange-800 border-orange-200';
    case 'founder':
      return 'bg-red-100 text-red-800 border-red-200';
    case 'external_recruiter':
      return 'bg-muted text-foreground border-border';
    default:
      return 'bg-muted text-secondary-foreground border-border';
  }
}

// Generate initials from full name
function getInitials(fullName: string): string {
  const parts = fullName.trim().split(' ');
  if (parts.length === 1) {
    return parts[0].substring(0, 2).toUpperCase();
  }
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function ContactCard({ contact, className = '', onDraftEmail }: ContactCardProps) {
  const [copied, setCopied] = useState(false);

  // Copy LinkedIn URL to clipboard
  const handleCopyLinkedIn = async () => {
    if (contact.linkedin_url) {
      try {
        await navigator.clipboard.writeText(contact.linkedin_url);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      } catch (err) {
        debugError('Failed to copy:', err);
      }
    }
  };

  // Open LinkedIn profile in new tab
  const handleOpenLinkedIn = () => {
    if (contact.linkedin_url) {
      window.open(contact.linkedin_url, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <div
      className={`
        bg-card border border-border rounded-lg p-4
        hover:border-primary-light hover:shadow-sm transition-all duration-200
        ${className}
      `}
    >
      <div className="flex items-start gap-3">
        {/* Avatar with initials - dark bg, always white text */}
        <div className="flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center text-white bg-primary">
          <span className="font-medium text-sm">
            {getInitials(contact.full_name)}
          </span>
        </div>

        {/* Contact info */}
        <div className="flex-1 min-w-0">
          {/* Name */}
          <p className="text-sm font-semibold text-foreground truncate">
            {contact.full_name}
          </p>

          {/* Title */}
          {contact.current_title && (
            <p className="text-xs text-secondary-foreground truncate mt-0.5">
              {contact.current_title}
            </p>
          )}

          {/* Headline (if different from title) */}
          {contact.headline && contact.headline !== contact.current_title && (
            <p className="text-xs text-muted-foreground truncate mt-0.5 italic">
              {contact.headline}
            </p>
          )}

          {/* Contact type badge + why_them UX label */}
          <div className="flex items-center gap-2 mt-2 flex-wrap">
            <span
              className={`
                inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border
                ${getContactTypeBadgeColor(contact.contact_type)}
              `}
            >
              {contact.contact_type_label}
            </span>

            {/* Show why_them (preferred) or relevance_reason as fallback */}
            {(contact.why_them || contact.relevance_reason) && (
              <span className="text-xs text-muted-foreground">
                {contact.why_them || contact.relevance_reason}
              </span>
            )}
          </div>
        </div>

        {/* Actions */}
        <div className="flex-shrink-0 flex items-center gap-1">
          {/* Draft Email button */}
          {onDraftEmail && (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => onDraftEmail(contact)}
              className="h-auto w-auto p-1.5 text-primary hover:bg-accent"
              title="Draft email"
              aria-label={`Draft email to ${contact.full_name || 'contact'}`}
            >
              <Mail className="w-4 h-4" />
            </Button>
          )}

          {contact.linkedin_url ? (
            <>
              {/* Open LinkedIn */}
              <Button
                variant="ghost"
                size="icon"
                onClick={handleOpenLinkedIn}
                className="h-auto w-auto p-1.5 text-primary hover:bg-accent"
                title="Open LinkedIn profile"
                aria-label={`Open LinkedIn profile for ${contact.full_name || 'contact'}`}
              >
                <Linkedin className="w-4 h-4" />
              </Button>

              {/* Copy LinkedIn URL */}
              <Button
                variant="ghost"
                size="icon"
                onClick={handleCopyLinkedIn}
                className={`h-auto w-auto p-1.5 ${
                  copied
                    ? 'text-green-600 bg-green-50 hover:bg-green-50'
                    : 'text-muted-foreground hover:bg-muted'
                }`}
                title={copied ? 'Copied!' : 'Copy LinkedIn URL'}
                aria-label={copied ? 'LinkedIn URL copied' : 'Copy LinkedIn URL'}
              >
                {copied ? (
                  <CheckCircle className="w-4 h-4" />
                ) : (
                  <Copy className="w-4 h-4" />
                )}
              </Button>
            </>
          ) : (
            <span className="text-xs text-muted-foreground flex items-center gap-1">
              <User className="w-4 h-4" />
              No profile
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
