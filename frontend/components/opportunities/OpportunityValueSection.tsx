// frontend/components/opportunities/OpportunityValueSection.tsx

'use client';

import React from 'react';
import { FileText, Lightbulb, Target, GraduationCap } from 'lucide-react';
import { getTierColorScheme } from './tierTheme';
import type { OpportunityValueSectionProps } from './types';

// Environment variable fallback for graph enrich UI elements
const ENV_SHOW_GRAPH_ENRICH = process.env.NEXT_PUBLIC_SHOW_GRAPH_ENRICH === 'true';

export default function OpportunityValueSection({
  description,
  whyYouFit,
  tier,
  isExpanded = false,
  industryFitExplanation,
  industryFitShare,
  showGraphEnrich,
  showMatchReasonsProminent = false,
  whyThisWorks,
  compact = false,
  stackedCompact = false,
  hideValueHeadings = false,
}: OpportunityValueSectionProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;

  // Don't render if no content at all
  if (!description && !whyYouFit) {
    return null;
  }

  // Only show explanation if flag is on, share > 0, AND explanation exists
  const showIndustryFitExplanation = shouldShowGraphEnrich &&
    (industryFitShare ?? 0) > 0 &&
    industryFitExplanation;

  // Get colors from centralized tier theme
  const colors = getTierColorScheme(tier);


  return (
    <div className={stackedCompact ? 'flex min-h-0 flex-1 flex-col gap-4' : 'space-y-4'}>
      {/* Why you match — shown FIRST when prominent mode (Matches view) */}
      {showMatchReasonsProminent && whyYouFit && (
        <div
          className={`rounded-xl border transition-all duration-300 ${
            stackedCompact
              ? 'rounded-[8px] px-4 py-2 bg-primary/[0.05] border-primary/[0.10] min-h-[96px]'
              : compact
                ? 'p-2.5 bg-emerald-50/30 border-emerald-100/50 min-h-[76px]'
                : 'p-4 bg-emerald-50/50 border-emerald-100 min-h-[90px]'
          }`}
        >
          {!hideValueHeadings && (
            <div className={`flex items-center gap-1.5 mb-1.5 opacity-80 ${compact ? 'mb-1' : 'mb-2'}`}>
              <Target className={`${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} ${colors.iconColor}`} />
              <span
                className={`font-bold uppercase tracking-wider font-card text-muted-foreground ${compact ? 'text-[12px]' : 'text-[12px]'}`}
              >
                Why you match
              </span>
            </div>
          )}
          <p
            className={`font-medium leading-relaxed font-card text-foreground ${
              stackedCompact ? 'text-[13px] line-clamp-3' : compact ? 'text-[12px] line-clamp-3' : 'text-[13px]'
            }`}
          >
            {whyYouFit}
          </p>
        </div>
      )}

      {/* Description — always visible, truncated when collapsed */}
      {(description || !isExpanded) && (
        <div
          className={`${
            stackedCompact
              ? 'border-t border-border-light pt-4 min-h-[88px]'
              : compact
                ? 'px-0.5 min-h-[60px]'
                : 'px-1 min-h-[80px]'
          }`}
        >
          {!hideValueHeadings && (
            <div className={`flex items-center gap-1.5 opacity-60 ${compact ? 'mb-1' : 'mb-1.5'}`}>
              <FileText className={`text-muted-foreground ${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'}`} />
              <span
                className={`font-bold uppercase tracking-wider font-card text-secondary-foreground ${compact ? 'text-[12px]' : 'text-[12px]'}`}
              >
                Description
              </span>
            </div>
          )}
          <p
            className={`leading-relaxed overflow-hidden font-card text-secondary-foreground ${
              stackedCompact
                ? `text-[13px] ${!isExpanded ? 'line-clamp-3' : ''}`
                : compact
                ? `text-[12px] ${
                    !isExpanded
                      ? showMatchReasonsProminent && whyYouFit
                        ? 'line-clamp-1'
                        : 'line-clamp-2'
                      : ''
                  }`
                : `text-[13px] ${!isExpanded ? 'line-clamp-3' : ''}`
            }`}
            style={{
              display: !isExpanded ? '-webkit-box' : 'block',
              WebkitLineClamp: !isExpanded ? (stackedCompact ? 3 : compact ? (showMatchReasonsProminent && whyYouFit ? 1 : 2) : 3) : 'none',
              WebkitBoxOrient: 'vertical'
            }}
          >
            {description || 'Company description not available.'}
          </p>
        </div>
      )}

      {/* Why you'd fit — only when expanded (standard mode, not prominent) */}
      {!showMatchReasonsProminent && isExpanded && whyYouFit && (
        <div className={`pt-3 border-t border-border-light ${compact ? 'mt-3' : 'mt-4'}`}>
          <div className="flex items-center gap-1.5 mb-2 opacity-80">
            <Lightbulb className={`w-3.5 h-3.5 ${colors.iconColor}`} />
            <span
              className="font-bold uppercase tracking-wider text-[12px] font-card text-muted-foreground"
            >
              Why you'd fit
            </span>
          </div>
          <p
            className="text-[13px] leading-relaxed font-card text-secondary-foreground"
          >
            {whyYouFit}
          </p>
        </div>
      )}

      {/* Why this works — graph-based education path explanation (Week 3: E→P→I) */}
      {shouldShowGraphEnrich && isExpanded && whyThisWorks && (
        <div className="pt-3 border-t mt-4 border-border-light">
          <div className="flex items-center gap-1.5 mb-2 opacity-80">
            <GraduationCap className="w-3.5 h-3.5 text-emerald-600" />
            <span
              className="font-bold uppercase tracking-wider text-[12px] font-card text-muted-foreground"
            >
              Why this works
            </span>
          </div>
          <p
            className="text-[13px] leading-relaxed font-card text-secondary-foreground"
          >
            {whyThisWorks}
          </p>
        </div>
      )}

    </div>
  );
}
