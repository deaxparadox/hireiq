// frontend/components/opportunities/OpportunityValueSection.tsx

'use client';

import React, { memo } from 'react';
import { FileText, Lightbulb, Target, GraduationCap } from 'lucide-react';
import { getTierColorScheme } from './tierTheme';
import type { OpportunityValueSectionProps } from './types';

// Environment variable fallback for graph enrich UI elements
const ENV_SHOW_GRAPH_ENRICH = process.env.NEXT_PUBLIC_SHOW_GRAPH_ENRICH === 'true';

function OpportunityValueSection({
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
    <div className={stackedCompact ? 'flex min-h-0 flex-1 flex-col' : 'space-y-0'}>
      {/* Why you match — shown FIRST when prominent mode (Matches view) */}
      {showMatchReasonsProminent && whyYouFit && (
        <div
          className={`border-t border-b border-ui-border-cool ${
            stackedCompact
              ? 'px-0 pt-3 pb-4 min-h-[96px]'
              : compact
                ? 'px-0.5 pt-2.5 pb-3 min-h-[76px]'
                : 'px-1 pt-3 pb-4 min-h-[90px]'
          }`}
        >
          {!hideValueHeadings && (
            <div className={`flex items-center gap-1.5 ${compact ? 'mb-1.5' : 'mb-2.5'}`}>
              <Target className={`${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} ${colors.iconColor}`} />
              <span
                className={`font-bold uppercase tracking-wider font-card text-foreground ${compact ? 'text-[12px]' : 'text-[12px]'}`}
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

      {/* Description — only when not in match-style value layout (About lives under View Insights) */}
      {!showMatchReasonsProminent && (description || !isExpanded) && (
        <div
          className={`${
            stackedCompact
              ? 'border-t border-border-light pt-4 min-h-[88px]'
              : compact
                ? 'px-0.5 pt-3 min-h-[60px]'
                : 'px-1 pt-4 min-h-[80px]'
          }`}
        >
          {!hideValueHeadings && (
            <div className={`flex items-center gap-1.5 ${compact ? 'mb-1.5' : 'mb-2'}`}>
              <FileText className={`text-foreground/80 ${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'}`} />
              <span
                className={`font-bold uppercase tracking-wider font-card text-foreground ${compact ? 'text-[12px]' : 'text-[12px]'}`}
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

      {/* Why you match — only when expanded (standard mode, not prominent) */}
      {!showMatchReasonsProminent && isExpanded && whyYouFit && (
        <div className={`pt-3 border-t border-ui-border-cool ${compact ? 'mt-3' : 'mt-4'}`}>
          <div className="flex items-center gap-1.5 mb-2.5">
            <Lightbulb className={`w-3.5 h-3.5 ${colors.iconColor}`} />
            <span
              className="font-bold uppercase tracking-wider text-[12px] font-card text-foreground"
            >
              Why you match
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
        <div className="mt-4 border-t border-ui-border-cool pt-3">
          <div className="flex items-center gap-1.5 mb-2.5">
            <GraduationCap className="w-3.5 h-3.5 text-emerald-600" />
            <span
              className="font-bold uppercase tracking-wider text-[12px] font-card text-foreground"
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

export default memo(OpportunityValueSection);
