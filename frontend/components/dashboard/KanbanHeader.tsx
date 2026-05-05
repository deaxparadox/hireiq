// frontend/components/dashboard/KanbanHeader.tsx
// Header bar with title, count badge, search input, industry filter, close button

import React from 'react';
import { Search, X, ChevronDown } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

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
    <header className="section-header border-b flex-wrap">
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
      <div className="flex min-w-0 shrink basis-full flex-wrap items-center justify-end gap-2 sm:basis-auto sm:flex-nowrap sm:shrink-0">
        {isAuthenticated && (
          <>
            <div className="relative w-full max-w-[7.75rem] sm:w-auto sm:max-w-none">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none text-landing-text-muted" />
              <Input
                type="text"
                placeholder="Search..."
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                className="w-full min-w-[5rem] max-w-[7.75rem] pl-8 pr-2.5 py-1.5 rounded-full text-[13px] focus-visible:ring-2 focus-visible:ring-primary/30 bg-card h-auto border border-landing-border text-landing-text sm:max-w-none sm:w-[7.25rem] md:w-[8rem]"
              />
            </div>
            <Select value={selectedIndustry} onValueChange={(val) => onIndustryChange(val)}>
              <SelectTrigger
                className="rounded-full pl-3 pr-8 py-1.5 text-[13px] focus:ring-2 focus:ring-primary/30 bg-card cursor-pointer h-auto min-h-10 w-fit max-w-[10rem] min-w-[8rem] shrink-0 border-landing-border text-landing-text"
              >
                <SelectValue placeholder="All industries" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All industries</SelectItem>
                {industries.map(industry => (
                  <SelectItem key={industry} value={industry}>{industry}</SelectItem>
                ))}
              </SelectContent>
            </Select>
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
