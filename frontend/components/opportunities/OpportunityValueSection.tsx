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
  positioningAdvice,
  tier,
  isExpanded = false,
  industryFitExplanation,
  industryFitShare,
  showGraphEnrich,
  showMatchReasonsProminent = false,
  whyThisWorks,
  compact = false,
  hideValueHeadings = false,
}: OpportunityValueSectionProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;

  // Don't render if no content at all
  if (!description && !whyYouFit && (!positioningAdvice || positioningAdvice.length === 0)) {
    return null;
  }

  // Only show explanation if flag is on, share > 0, AND explanation exists
  const showIndustryFitExplanation = shouldShowGraphEnrich &&
    (industryFitShare ?? 0) > 0 &&
    industryFitExplanation;

  // Get colors from centralized tier theme
  const colors = getTierColorScheme(tier);

  // Clean positioning advice (remove emoji and bullet points)
  const cleanAdvice = (text: string) => {
    return text
      .replace(/^[•\-]\s*/, '') // Remove leading bullets
      .replace(/[\u{1F300}-\u{1F9FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]|[\u{1F600}-\u{1F64F}]|[\u{1F680}-\u{1F6FF}]/gu, '') // Remove emoji
      .trim();
  };

  return (
    <div className="space-y-4">
      {/* Why you match — shown FIRST when prominent mode (Matches view) */}
      {showMatchReasonsProminent && (
        <div 
          className={`rounded-xl border transition-all duration-300 ${
            compact ? 'p-2.5 bg-emerald-50/30 border-emerald-100/50 min-h-[76px]' : 'p-4 bg-emerald-50/50 border-emerald-100 min-h-[90px]'
          }`}
        >
          {whyYouFit ? (
            <>
              {!hideValueHeadings && (
                <div className={`flex items-center gap-1.5 mb-1.5 opacity-80 ${compact ? 'mb-1' : 'mb-2'}`}>
                  <Target className={`${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} ${colors.iconColor}`} />
                  <span 
                    className={`font-bold uppercase tracking-wider text-gray-500 ${compact ? 'text-[12px]' : 'text-[12px]'}`}
                    style={{ fontFamily: 'var(--font-family-card)' }}
                  >
                    Why you match
                  </span>
                </div>
              )}
              <p
                className={`text-gray-800 font-medium leading-relaxed ${
                  compact ? 'text-[12px] line-clamp-3' : 'text-[13px]'
                }`}
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                {whyYouFit}
              </p>
            </>
          ) : (
             <div className="flex items-center justify-start h-full opacity-30 italic text-[11px] text-gray-400 ml-5">
               No specific match reason provided
             </div>
          )}
        </div>
      )}

      {/* Description — always visible, truncated when collapsed */}
      {(description || !isExpanded) && (
        <div className={`${compact ? 'px-0.5 min-h-[60px]' : 'px-1 min-h-[80px]'}`}>
          {!hideValueHeadings && (
            <div className={`flex items-center gap-1.5 opacity-60 ${compact ? 'mb-1' : 'mb-1.5'}`}>
              <FileText className={`${compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} text-gray-400`} />
              <span 
                className={`font-bold uppercase tracking-wider text-gray-600 ${compact ? 'text-[12px]' : 'text-[12px]'}`}
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                Description
              </span>
            </div>
          )}
          <p
            className={`text-gray-600 leading-relaxed overflow-hidden ${
              compact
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
              fontFamily: 'var(--font-family-card)',
              display: !isExpanded ? '-webkit-box' : 'block',
              WebkitLineClamp: !isExpanded ? (compact ? (showMatchReasonsProminent && whyYouFit ? 1 : 2) : 3) : 'none',
              WebkitBoxOrient: 'vertical'
            }}
          >
            {description || 'Company description not available.'}
          </p>
        </div>
      )}

      {/* Why you'd fit — only when expanded (standard mode, not prominent) */}
      {!showMatchReasonsProminent && isExpanded && whyYouFit && (
        <div className={`pt-3 border-t border-gray-100 ${compact ? 'mt-3' : 'mt-4'}`}>
          <div className="flex items-center gap-1.5 mb-2 opacity-80">
            <Lightbulb className={`w-3.5 h-3.5 ${colors.iconColor}`} />
            <span 
              className="font-bold uppercase tracking-wider text-gray-500 text-[12px]"
              style={{ fontFamily: 'var(--font-family-card)' }}
            >
              Why you'd fit
            </span>
          </div>
          <p 
            className="text-[13px] text-gray-700 leading-relaxed"
            style={{ fontFamily: 'var(--font-family-card)' }}
          >
            {whyYouFit}
          </p>
        </div>
      )}

      {/* Why this works — graph-based education path explanation (Week 3: E→P→I) */}
      {shouldShowGraphEnrich && isExpanded && whyThisWorks && (
        <div className="pt-3 border-t border-gray-100 mt-4">
          <div className="flex items-center gap-1.5 mb-2 opacity-80">
            <GraduationCap className="w-3.5 h-3.5 text-emerald-600" />
            <span 
              className="font-bold uppercase tracking-wider text-gray-500 text-[12px]"
              style={{ fontFamily: 'var(--font-family-card)' }}
            >
              Why this works
            </span>
          </div>
          <p 
            className="text-[13px] text-gray-700 leading-relaxed"
            style={{ fontFamily: 'var(--font-family-card)' }}
          >
            {whyThisWorks}
          </p>
        </div>
      )}

      {/* How to position yourself — only when expanded */}
      {isExpanded && positioningAdvice && positioningAdvice.length > 0 && (
        <div className="pt-3 border-t border-gray-100 mt-4">
          <div className="flex items-center gap-1.5 mb-3 opacity-80">
            <Target className="w-3.5 h-3.5 text-amber-600" />
            <span 
              className="font-bold uppercase tracking-wider text-gray-500 text-[12px]"
              style={{ fontFamily: 'var(--font-family-card)' }}
            >
              Strategic Advice
            </span>
          </div>
          <div className="space-y-3">
            {positioningAdvice.slice(0, 3).map((advice, index) => (
              <div key={index} className="flex gap-3">
                <span className="flex-shrink-0 w-5 h-5 rounded-full bg-gray-50 border border-gray-200 flex items-center justify-center text-[10px] font-bold text-gray-500 mt-0.5 shadow-sm">
                  {index + 1}
                </span>
                <p 
                  className="flex-1 text-[12px] text-gray-700 leading-relaxed"
                  style={{ fontFamily: 'var(--font-family-card)' }}
                >
                  {cleanAdvice(advice)}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
