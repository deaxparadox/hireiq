/**
 * Sprint 3b Story 1 + Story 3: Apply Now company grid (canonical panel for browse / discover).
 *
 * Story 3: green-accent ApplyNowCard — score, jobs, tags, Apply CTA; sorted by composite_score.
 */
'use client';

import React, { useMemo } from 'react';
import ApplyNowCard from './ApplyNowCard';
import type { Company } from '../opportunities/types';

export interface CompaniesPanelProps {
  companies: Company[];
  /** Highlight job tags that appear in this list (e.g. resume_skills). */
  userSkills?: string[];
  /** Bearer token for lazy enrichment (Sprint 3b Story 4). */
  accessToken?: string;
  /** When false, omit the “Apply now” section chrome (e.g. nested inside another heading). */
  showSectionHeader?: boolean;
  savedCompanyIds?: string[];
  onSave?: (company: Company) => void;
  className?: string;
}

function sortByCompositeScore(companies: Company[]): Company[] {
  return [...companies].sort((a, b) => {
    const sa = a.composite_score;
    const sb = b.composite_score;
    if (sa == null && sb == null) return 0;
    if (sa == null) return 1;
    if (sb == null) return -1;
    return sb - sa;
  });
}

export default function CompaniesPanel({
  companies,
  userSkills,
  accessToken,
  showSectionHeader = true,
  savedCompanyIds = [],
  onSave,
  className = '',
}: CompaniesPanelProps) {
  const sorted = useMemo(() => sortByCompositeScore(companies), [companies]);
  const skillSet = useMemo(() => {
    if (!userSkills?.length) return undefined;
    return new Set(userSkills.map((s) => String(s).trim().toLowerCase()).filter(Boolean));
  }, [userSkills]);

  return (
    <div className={`space-y-3 ${className}`}>
      {showSectionHeader && (
        <header className="flex flex-wrap items-center gap-2 px-0.5">
          <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.6)]" aria-hidden />
          <h2
            className="text-sm font-semibold text-emerald-900 tracking-tight"
            style={{ fontFamily: 'var(--font-family-card)' }}
          >
            Apply now
          </h2>
          <span className="text-[11px] font-medium text-emerald-800/70">Open roles ranked for your profile</span>
        </header>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-start">
        {sorted.map((company, index) => {
          const companyId = company.company_id || company.id || company.name;
          return (
            <ApplyNowCard
              key={company.id || company.company_id || `${company.name}-${index}`}
              company={company}
              isSaved={savedCompanyIds.includes(String(companyId))}
              onSave={onSave}
              userSkillTerms={skillSet}
              accessToken={accessToken}
            />
          );
        })}
      </div>
    </div>
  );
}
