// frontend/components/dashboard/KanbanHeader.tsx
// Header bar with title, count badge, search input, industry filter, close button

import React from 'react';
import { Search, X, ChevronDown } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface KanbanHeaderProps {
  searchQuery: string;
  onSearchChange: (query: string) => void;
  selectedIndustry: string;
  onIndustryChange: (industry: string) => void;
  industries: string[];
  filteredCount: number;
  totalCount: number;
  isAuthenticated: boolean;
  embedInPage?: boolean;
  onClose: () => void;
}

export default function KanbanHeader({
  searchQuery,
  onSearchChange,
  selectedIndustry,
  onIndustryChange,
  industries,
  filteredCount,
  totalCount,
  isAuthenticated,
  embedInPage,
  onClose,
}: KanbanHeaderProps) {
  return (
    <header className="section-header border-b">
      <div className="section-header-icon" aria-hidden>
        <svg
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          strokeWidth={1.5}
          stroke="currentColor"
          className="w-5 h-5"
          aria-hidden
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M12 3c2.755 0 5.455.232 8.083.678.533.09.917.556.917 1.096v1.044a2.25 2.25 0 0 1-.659 1.591l-5.432 5.432a2.25 2.25 0 0 0-.659 1.591v2.927a2.25 2.25 0 0 1-1.244 2.013L9.75 21v-6.568a2.25 2.25 0 0 0-.659-1.591L3.659 7.409A2.25 2.25 0 0 1 3 5.818V4.774c0-.54.384-1.006.917-1.096A48.32 48.32 0 0 1 12 3Z" />
        </svg>
      </div>
      <div className="section-header-text">
        <div className="flex items-center gap-3">
          <h1 className="section-header-title">Shortlist</h1>
          {isAuthenticated && (
            <span
              className="px-2.5 py-0.5 rounded-full bg-accent text-primary text-[11px] font-bold tabular-nums mt-0.5 ring-1 ring-primary/10 font-card"
            >
              {filteredCount} / {totalCount}
            </span>
          )}
        </div>
        <p className="section-header-subtitle">
          Manage your target companies and track your application progress
        </p>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        {isAuthenticated && (
          <>
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" style={{ color: 'var(--landing-text-muted)' }} />
              <input
                type="text"
                placeholder="Search..."
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                className="w-[160px] pl-8 pr-3 py-1.5 rounded-full text-[13px] focus:outline-none focus:ring-2 focus:ring-primary/30 bg-white"
                style={{ border: '1px solid var(--landing-border)', color: 'var(--landing-text)' }}
              />
            </div>
            <div className="relative">
              <select
                value={selectedIndustry}
                onChange={(e) => onIndustryChange(e.target.value)}
                className="appearance-none rounded-full border pl-3 pr-8 py-1.5 text-[13px] focus:outline-none focus:ring-2 focus:ring-primary/30 bg-white cursor-pointer max-w-[135px] truncate"
                style={{ borderColor: 'var(--landing-border)', color: 'var(--landing-text)' }}
              >
                <option value="all">All industries</option>
                {industries.map(industry => (
                  <option key={industry} value={industry}>{industry}</option>
                ))}
              </select>
              <ChevronDown className="w-3.5 h-3.5 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none opacity-50" style={{ color: 'var(--landing-text)' }} />
            </div>
          </>
        )}
        {!embedInPage && (
          <Button variant="ghost" size="icon" type="button" onClick={onClose} aria-label="Close" className="section-header-close [&_svg]:size-auto">
            <X className="w-5 h-5" strokeWidth={1.5} />
          </Button>
        )}
      </div>
    </header>
  );
}
