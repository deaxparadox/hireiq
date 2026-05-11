// frontend/components/opportunities/FilteredCompanyList.tsx
// Client-side filter + sort for chat search results (no refetch).

"use client";

import React, { useState, useMemo, useCallback, useEffect, useRef } from 'react';
import { SlidersHorizontal, X, ChevronDown } from 'lucide-react';
import OpportunityCard from './OpportunityCard';
import type { Company } from '../../types';
import { trackMatchShown, trackFirstMatchAt } from '@/lib/analytics';
import { useDebounce } from '@/hooks/useDebounce';

// Session-scoped flag so `first_match_at` fires exactly once per session.
const FIRST_MATCH_SESSION_KEY = 'analytics_first_match_fired';

type CompanySizeFilter = 'startup' | 'mid' | 'enterprise';
type PostedDateFilter = '24h' | '7d' | '30d';
type WorkModeFilter = 'remote' | 'hybrid' | 'onsite';

interface FilteredCompanyListProps {
  companies: Company[];
  onSave?: (company: Company) => void;
  savedCompanyIds?: Array<string | number>;
  showGraphEnrich?: boolean;
}

const INITIAL_DISPLAY = 10;

export default function FilteredCompanyList({
  companies,
  onSave,
  savedCompanyIds = [],
  showGraphEnrich,
}: FilteredCompanyListProps) {
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [industryFilter, setIndustryFilter] = useState('');
  const [sortBy, setSortBy] = useState<'best_match' | 'salary' | 'date'>('best_match');
  const [companySizeFilters, setCompanySizeFilters] = useState<CompanySizeFilter[]>([]);
  const [minSalary, setMinSalary] = useState<number | ''>('');
  const [maxSalary, setMaxSalary] = useState<number | ''>('');
  const [postedDate, setPostedDate] = useState<PostedDateFilter | ''>('');
  const [workModes, setWorkModes] = useState<WorkModeFilter[]>([]);
  const [showAll, setShowAll] = useState(false);

  const activeFilterCount = [
    industryFilter !== '',
    searchText !== '',
    sortBy !== 'best_match',
    minSalary !== '' || maxSalary !== '',
    postedDate !== '',
    companySizeFilters.length > 0,
    workModes.length > 0,
  ].filter(Boolean).length;

  const hasActiveFilters = activeFilterCount > 0;

  const clearAll = useCallback(() => {
    setSearchText('');
    setIndustryFilter('');
    setSortBy('best_match');
    setCompanySizeFilters([]);
    setMinSalary('');
    setMaxSalary('');
    setPostedDate('');
    setWorkModes([]);
  }, []);

  const toggleCompanySize = useCallback((size: CompanySizeFilter) => {
    setCompanySizeFilters(prev =>
      prev.includes(size) ? prev.filter(s => s !== size) : [...prev, size]
    );
  }, []);

  const toggleWorkMode = useCallback((mode: WorkModeFilter) => {
    setWorkModes(prev =>
      prev.includes(mode) ? prev.filter(m => m !== mode) : [...prev, mode]
    );
  }, []);

  // Collapse "show all" whenever any filter changes so the list starts fresh
  const filterKey = `${searchText}|${industryFilter}|${sortBy}|${minSalary}|${maxSalary}|${postedDate}|${companySizeFilters.join(',')}|${workModes.join(',')}`;
  useEffect(() => { setShowAll(false); }, [filterKey]);

  const industriesInResults = useMemo(() => {
    const seen = new Set<string>();
    companies.forEach(c => {
      const ind = (c.industry || '').trim();
      if (ind) seen.add(ind);
    });
    return Array.from(seen).sort((a, b) => a.localeCompare(b));
  }, [companies]);

  const inferCompanySize = useCallback((c: Company): CompanySizeFilter | null => {
    const upper = c.employees_max ?? c.employees_min;
    if (upper == null) return null;
    if (upper < 50) return 'startup';
    if (upper < 1000) return 'mid';
    return 'enterprise';
  }, []);

  const getBestJob = useCallback((c: Company) => c.matching_jobs?.[0] ?? null, []);

  const getJobSalaryRange = useCallback((c: Company) => {
    const job = getBestJob(c);
    return { min: job?.salary_min_usd, max: job?.salary_max_usd };
  }, [getBestJob]);

  const getJobDate = useCallback((c: Company): Date | null => {
    const job = getBestJob(c);
    const raw = job?.posted_at || job?.last_seen_at || job?.first_seen_at;
    if (!raw) return null;
    const d = new Date(raw);
    return Number.isNaN(d.getTime()) ? null : d;
  }, [getBestJob]);

  const inferWorkMode = useCallback((c: Company): WorkModeFilter | null => {
    const job = getBestJob(c);
    const haystack = [job?.location, job?.title, ...(job?.tags ?? [])]
      .filter(Boolean).join(' ').toLowerCase();
    if (!haystack) return null;
    if (haystack.includes('remote')) return 'remote';
    if (haystack.includes('hybrid')) return 'hybrid';
    if (haystack.includes('onsite') || haystack.includes('on-site') || haystack.includes('on site')) return 'onsite';
    return null;
  }, [getBestJob]);

  // Audit F6: debounce the free-text search so each keystroke doesn't trigger
  // a full filter+sort re-evaluation. 300ms felt instant in manual testing.
  const debouncedSearchText = useDebounce(searchText, 300);

  const filtered = useMemo(() => {
    const now = Date.now();
    const salaryMin = typeof minSalary === 'number' ? minSalary : undefined;
    const salaryMax = typeof maxSalary === 'number' ? maxSalary : undefined;
    const postedCutoffMs =
      postedDate === '24h' ? 86_400_000 :
      postedDate === '7d' ? 604_800_000 :
      postedDate === '30d' ? 2_592_000_000 :
      null;

    let result = companies.filter(c => {
      if (debouncedSearchText) {
        const q = debouncedSearchText.toLowerCase();
        const hay = [c.name, c.industry, c.description, c.location]
          .filter(Boolean).join(' ').toLowerCase();
        if (!hay.includes(q)) return false;
      }

      if (industryFilter) {
        if ((c.industry || '').trim() !== industryFilter) return false;
      }

      if (companySizeFilters.length > 0) {
        const size = inferCompanySize(c);
        if (size && !companySizeFilters.includes(size)) return false;
      }

      if (salaryMin != null || salaryMax != null) {
        const { min: sMin, max: sMax } = getJobSalaryRange(c);
        if (sMin != null || sMax != null) {
          const effectiveMin = sMin ?? sMax;
          const effectiveMax = sMax ?? sMin;
          if (salaryMin != null && effectiveMax != null && effectiveMax < salaryMin) return false;
          if (salaryMax != null && effectiveMin != null && effectiveMin > salaryMax) return false;
        }
      }

      if (postedCutoffMs != null) {
        const d = getJobDate(c);
        if (d && now - d.getTime() > postedCutoffMs) return false;
      }

      if (workModes.length > 0) {
        const mode = inferWorkMode(c);
        if (mode && !workModes.includes(mode)) return false;
      }

      return true;
    });

    if (sortBy === 'salary') {
      result = [...result].sort((a, b) => {
        const getMax = (c: Company) => {
          const { min, max } = getJobSalaryRange(c);
          return max ?? min ?? 0;
        };
        return getMax(b) - getMax(a);
      });
    } else if (sortBy === 'date') {
      result = [...result].sort((a, b) => {
        const da = getJobDate(a)?.getTime() ?? 0;
        const db = getJobDate(b)?.getTime() ?? 0;
        return db - da;
      });
    }

    return result;
  }, [
    companies, debouncedSearchText, industryFilter, companySizeFilters, minSalary, maxSalary,
    postedDate, workModes, sortBy, inferCompanySize, getJobSalaryRange, getJobDate, inferWorkMode,
  ]);

  const visible = showAll ? filtered : filtered.slice(0, INITIAL_DISPLAY);
  const hiddenCount = filtered.length - visible.length;

  // Audit G2: fire `match_shown` once per company id per mount of this list
  // (re-renders driven by filter changes don't re-fire — only newly-visible
  // companies are tracked). Also fire `first_match_at` exactly once per
  // session the first time any match is visible.
  const trackedIdsRef = useRef<Set<string>>(new Set());
  const mountedAtRef = useRef<number>(typeof performance !== 'undefined' ? performance.now() : Date.now());
  useEffect(() => {
    if (visible.length === 0) return;
    for (let i = 0; i < visible.length; i += 1) {
      const company = visible[i];
      const id = String(company.id ?? '');
      if (!id || trackedIdsRef.current.has(id)) continue;
      trackedIdsRef.current.add(id);
      trackMatchShown({
        company_id: id,
        position: i,
        source: 'chat',
      });
    }
    if (typeof window !== 'undefined') {
      try {
        if (!window.sessionStorage.getItem(FIRST_MATCH_SESSION_KEY)) {
          window.sessionStorage.setItem(FIRST_MATCH_SESSION_KEY, '1');
          const elapsed = Math.round(
            (typeof performance !== 'undefined' ? performance.now() : Date.now()) - mountedAtRef.current,
          );
          trackFirstMatchAt({ elapsed_ms: Math.max(elapsed, 0), source: 'chat' });
        }
      } catch {
        // sessionStorage can throw in private mode — swallow.
      }
    }
  }, [visible]);

  return (
    <div className="space-y-3">
      {/* Filter bar — only show when there's more than one result */}
      {companies.length > 1 && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 flex-wrap">
            <button
              type="button"
              onClick={() => setFiltersOpen(o => !o)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12px] font-semibold transition-colors ${
                hasActiveFilters
                  ? 'border-primary/25 bg-primary/10 text-primary'
                  : 'border-border bg-background text-secondary-foreground hover:border-primary/20'
              }`}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Filters
              {hasActiveFilters && (
                <span className="ml-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-primary text-[10px] text-white font-bold">
                  {activeFilterCount}
                </span>
              )}
            </button>

            <span className="text-[12px] text-muted-foreground">
              {hasActiveFilters
                ? `${filtered.length} of ${companies.length} companies`
                : `${companies.length} companies`}
            </span>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearAll}
                className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground transition-colors"
              >
                <X className="h-3 w-3" />
                Clear
              </button>
            )}
          </div>

          {filtersOpen && (
            <div className="rounded-xl border border-border bg-background p-4 space-y-4">
              {/* Row 1: Search + Industry + Sort */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                    Search
                  </label>
                  <input
                    type="text"
                    placeholder="Name, industry, location…"
                    className="h-9 w-full rounded-lg border border-border bg-card px-3 text-[13px] text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/20"
                    value={searchText}
                    onChange={e => setSearchText(e.target.value)}
                  />
                </div>

                {industriesInResults.length > 0 && (
                  <div>
                    <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                      Industry
                    </label>
                    <div className="relative">
                      <select
                        className="h-9 w-full appearance-none rounded-lg border border-border bg-card pl-3 pr-8 text-[13px] text-foreground focus:outline-none focus:ring-2 focus:ring-primary/20"
                        value={industryFilter}
                        onChange={e => setIndustryFilter(e.target.value)}
                      >
                        <option value="">All industries</option>
                        {industriesInResults.map(ind => (
                          <option key={ind} value={ind}>{ind}</option>
                        ))}
                      </select>
                      <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                    </div>
                  </div>
                )}

                <div>
                  <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                    Sort by
                  </label>
                  <div className="relative">
                    <select
                      className="h-9 w-full appearance-none rounded-lg border border-border bg-card pl-3 pr-8 text-[13px] text-foreground focus:outline-none focus:ring-2 focus:ring-primary/20"
                      value={sortBy}
                      onChange={e => setSortBy(e.target.value as typeof sortBy)}
                    >
                      <option value="best_match">Best match</option>
                      <option value="salary">Salary (high → low)</option>
                      <option value="date">Most recent</option>
                    </select>
                    <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                  </div>
                </div>
              </div>

              {/* Row 2: Salary */}
              <div>
                <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                  Salary (USD / yr)
                </label>
                <div className="flex items-center gap-2">
                  <input
                    type="number"
                    inputMode="numeric"
                    placeholder="Min"
                    className="h-9 w-full rounded-lg border border-border bg-card px-3 text-[13px] text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/20"
                    value={minSalary}
                    onChange={e => setMinSalary(e.target.value ? Number(e.target.value) : '')}
                  />
                  <span className="shrink-0 text-[12px] text-muted-foreground">–</span>
                  <input
                    type="number"
                    inputMode="numeric"
                    placeholder="Max"
                    className="h-9 w-full rounded-lg border border-border bg-card px-3 text-[13px] text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/20"
                    value={maxSalary}
                    onChange={e => setMaxSalary(e.target.value ? Number(e.target.value) : '')}
                  />
                </div>
              </div>

              {/* Row 3: Company size + Work mode + Posted date */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                    Company size
                  </label>
                  <div className="flex flex-wrap gap-1.5">
                    {([
                      { key: 'startup', label: 'Startup' },
                      { key: 'mid', label: 'Mid' },
                      { key: 'enterprise', label: 'Enterprise' },
                    ] as const).map(opt => {
                      const active = companySizeFilters.includes(opt.key);
                      return (
                        <button
                          key={opt.key}
                          type="button"
                          onClick={() => toggleCompanySize(opt.key)}
                          className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                            active
                              ? 'border-primary/25 bg-primary/10 text-primary'
                              : 'border-border bg-card text-secondary-foreground hover:border-primary/20'
                          }`}
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                    Work mode
                  </label>
                  <div className="flex flex-wrap gap-1.5">
                    {([
                      { key: 'remote', label: 'Remote' },
                      { key: 'hybrid', label: 'Hybrid' },
                      { key: 'onsite', label: 'Onsite' },
                    ] as const).map(opt => {
                      const active = workModes.includes(opt.key);
                      return (
                        <button
                          key={opt.key}
                          type="button"
                          onClick={() => toggleWorkMode(opt.key)}
                          className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                            active
                              ? 'border-primary/25 bg-primary/10 text-primary'
                              : 'border-border bg-card text-secondary-foreground hover:border-primary/20'
                          }`}
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                    Posted
                  </label>
                  <div className="relative">
                    <select
                      className="h-9 w-full appearance-none rounded-lg border border-border bg-card pl-3 pr-8 text-[13px] text-foreground focus:outline-none focus:ring-2 focus:ring-primary/20"
                      value={postedDate}
                      onChange={e => setPostedDate((e.target.value as PostedDateFilter) || '')}
                    >
                      <option value="">Any time</option>
                      <option value="24h">Last 24h</option>
                      <option value="7d">Last 7 days</option>
                      <option value="30d">Last 30 days</option>
                    </select>
                    <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Results */}
      {filtered.length === 0 ? (
        <div className="rounded-xl border border-border bg-background px-4 py-6 text-center text-[13px] text-muted-foreground">
          No companies match these filters.{' '}
          <button
            type="button"
            onClick={clearAll}
            className="text-primary underline hover:no-underline"
          >
            Clear filters
          </button>
        </div>
      ) : (
        <>
          {visible.map((company, idx) => (
            <OpportunityCard
              key={company.id || `${company.name}-${idx}`}
              opportunity={company}
              onSave={onSave}
              isSaved={savedCompanyIds.includes(company.id || company.name)}
              showGraphEnrich={showGraphEnrich}
              showMatchReasonsProminent
              compact
            />
          ))}
          {hiddenCount > 0 && (
            <button
              type="button"
              onClick={() => setShowAll(true)}
              className="w-full py-2 text-sm text-muted-foreground hover:text-foreground border border-border/50 rounded-xl transition-colors"
            >
              Show {hiddenCount} more {hiddenCount === 1 ? 'company' : 'companies'}
            </button>
          )}
        </>
      )}
    </div>
  );
}
