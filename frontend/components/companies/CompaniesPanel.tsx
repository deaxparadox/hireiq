/**
 * Sprint 3b Story 1: Apply Now company grid (canonical panel for browse / discover).
 *
 * Renders OpportunityCard list with match_quality-driven badges (no Tier letters in UX).
 */
'use client';

import React from 'react';
import OpportunityCard from '../opportunities/OpportunityCard';
import type { Company } from '../opportunities/types';

export interface CompaniesPanelProps {
  companies: Company[];
  /** Prominent “why you match” (matches / discover) */
  showMatchReasonsProminent?: boolean;
  showGraphEnrich?: boolean;
  compact?: boolean;
  savedCompanyIds?: string[];
  onSave?: (company: Company) => void;
  onCardClick?: (company: Company) => void;
  className?: string;
}

export default function CompaniesPanel({
  companies,
  showMatchReasonsProminent = false,
  showGraphEnrich,
  compact = true,
  savedCompanyIds = [],
  onSave,
  onCardClick,
  className = '',
}: CompaniesPanelProps) {
  return (
    <div
      className={`grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-start ${className}`}
    >
      {companies.map((company, index) => {
        const companyId = company.company_id || company.id || company.name;
        return (
          <OpportunityCard
            key={company.id || company.company_id || `${company.name}-${index}`}
            compact={compact}
            opportunity={{
              ...company,
              type: 'company',
              industry: company.industry || 'Unknown',
              whyYouFit: company.match_reasons?.[0],
              positioningAdvice: company.positioning_advice,
            }}
            onSave={onSave}
            isSaved={savedCompanyIds.includes(String(companyId))}
            showMatchReasonsProminent={showMatchReasonsProminent}
            showGraphEnrich={showGraphEnrich}
            onCardClick={
              onCardClick
                ? () => onCardClick(company)
                : company.website
                  ? () => {
                      const w = company.website!;
                      window.open(
                        w.startsWith('http') ? w : `https://${w}`,
                        '_blank',
                        'noopener,noreferrer'
                      );
                    }
                  : undefined
            }
          />
        );
      })}
    </div>
  );
}
