// frontend/components/opportunities/OpportunityValueSection.tsx

'use client';

import React from 'react';
import { FileText, Lightbulb, Target } from 'lucide-react';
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
}: OpportunityValueSectionProps) {
  // Use server-driven flag if provided, otherwise fall back to env var
  const shouldShowGraphEnrich = showGraphEnrich ?? ENV_SHOW_GRAPH_ENRICH;

  // Don't render if no content at all
  if (!description && !whyYouFit && (!positioningAdvice || positioningAdvice.length === 0)) {
    return null;
  }

  // Only show explanation if flag is on, share > 0, AND explanation exists
  // FIX: Removed `industryFitShare &&` which returned 0 when share was 0, causing React to render "0"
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
    <div className="space-y-3">
      {/* Why you'd fit - shown FIRST when prominent mode is enabled (Matches view) */}
      {showMatchReasonsProminent && whyYouFit && (
        <div className={`p-3 pl-4 rounded-lg ${colors.sectionBg} border-l-2 ${colors.leftBorder}`}>
          <h4 className={`text-xs font-semibold ${colors.sectionText} mb-1.5 flex items-center gap-1.5`}>
            <Target className={`w-3.5 h-3.5 ${colors.iconColor}`} />
            Why you match
          </h4>
          <p className={`text-sm ${colors.adviceText} leading-relaxed max-w-3xl`}>
            {whyYouFit}
          </p>
          {/* Industry fit explanation (graph enrich) - muted italic line */}
          {showIndustryFitExplanation && (
            <p className="text-xs text-gray-500 italic mt-2">
              {industryFitExplanation}
            </p>
          )}
        </div>
      )}

      {/* Description - truncated to 2 lines when collapsed */}
      {description && (
        <div className="p-3 pl-4 rounded-lg bg-gray-50/60 border-l-2 border-l-gray-300">
          <h4 className="text-xs font-semibold text-gray-700 mb-1.5 flex items-center gap-1.5">
            <FileText className="w-3.5 h-3.5 text-gray-500" />
            Description
          </h4>
          <p className={`text-sm text-gray-600 leading-relaxed max-w-3xl ${!isExpanded ? 'line-clamp-2' : ''}`}>
            {description}
          </p>
        </div>
      )}

      {/* Why you'd fit - only shown when expanded (standard mode, not prominent) */}
      {!showMatchReasonsProminent && isExpanded && whyYouFit && (
        <div className={`p-3 pl-4 rounded-lg ${colors.sectionBg} border-l-2 ${colors.leftBorder}`}>
          <h4 className={`text-xs font-semibold ${colors.sectionText} mb-1.5 flex items-center gap-1.5`}>
            <Lightbulb className={`w-3.5 h-3.5 ${colors.iconColor}`} />
            Why you'd fit
          </h4>
          <p className={`text-sm ${colors.adviceText} leading-relaxed max-w-3xl`}>
            {whyYouFit}
          </p>
          {/* Industry fit explanation (graph enrich) - muted italic line */}
          {showIndustryFitExplanation && (
            <p className="text-xs text-gray-500 italic mt-2">
              {industryFitExplanation}
            </p>
          )}
        </div>
      )}

      {/* How to position yourself - only shown when expanded */}
      {isExpanded && positioningAdvice && positioningAdvice.length > 0 && (
        <div className="p-3 rounded-lg bg-amber-50/60 border border-amber-200/60">
          {/* Heading row */}
          <h4 className="text-xs font-semibold text-amber-900 mb-2.5 flex items-center gap-1.5">
            <Target className="w-3.5 h-3.5 text-amber-700" />
            How to position yourself
          </h4>

          {/* Numbered bullets - number badge on left, text on right */}
          <div className="space-y-2.5">
            {positioningAdvice.slice(0, 3).map((advice, index) => (
              <div key={index} className="flex gap-2.5">
                <span className="flex-shrink-0 w-5 h-5 rounded-full bg-amber-100 flex items-center justify-center text-xs font-semibold text-amber-800 border border-amber-300 mt-0.5">
                  {index + 1}
                </span>
                <p className="flex-1 text-sm text-amber-900/90 leading-relaxed">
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
