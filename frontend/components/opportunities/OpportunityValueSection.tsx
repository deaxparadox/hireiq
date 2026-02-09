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
    <div className="space-y-0">

      {/* Why you match — shown FIRST when prominent mode (Matches view) */}
      {showMatchReasonsProminent && whyYouFit && (
        <div className="pt-3 border-t border-gray-100">
          <h4
            style={{ fontFamily: 'var(--font-family-card)' }}
            className="text-sm font-bold text-gray-900 mb-1.5 flex items-center gap-1.5"
          >
            <Target className={`w-3.5 h-3.5 ${colors.iconColor}`} />
            Why you match
          </h4>
          <p className="text-sm text-gray-700 leading-relaxed">
            {whyYouFit}
          </p>
        </div>
      )}

      {/* Description — always visible, truncated when collapsed */}
      {description && (
        <div className={`pt-3 ${(showMatchReasonsProminent && whyYouFit) ? 'border-t border-gray-100 mt-3' : 'border-t border-gray-100'}`}>
          <h4
            style={{ fontFamily: 'var(--font-family-card)' }}
            className="text-sm font-bold text-gray-900 mb-1.5 flex items-center gap-1.5"
          >
            <FileText className="w-3.5 h-3.5 text-gray-400" />
            Description
          </h4>
          <p className={`text-sm text-gray-600 leading-relaxed ${!isExpanded ? 'line-clamp-2' : ''}`}>
            {description}
          </p>
        </div>
      )}

      {/* Why you'd fit — only when expanded (standard mode, not prominent) */}
      {!showMatchReasonsProminent && isExpanded && whyYouFit && (
        <div className="pt-3 border-t border-gray-100 mt-3">
          <h4
            style={{ fontFamily: 'var(--font-family-card)' }}
            className="text-sm font-bold text-gray-900 mb-1.5 flex items-center gap-1.5"
          >
            <Lightbulb className={`w-3.5 h-3.5 ${colors.iconColor}`} />
            Why you'd fit
          </h4>
          <p className="text-sm text-gray-700 leading-relaxed">
            {whyYouFit}
          </p>
        </div>
      )}

      {/* Why this works — graph-based education path explanation (Week 3: E→P→I) */}
      {/* Shown when expanded and graph enrich is enabled */}
      {shouldShowGraphEnrich && isExpanded && whyThisWorks && (
        <div className="pt-3 border-t border-gray-100 mt-3">
          <h4
            style={{ fontFamily: 'var(--font-family-card)' }}
            className="text-sm font-bold text-gray-900 mb-1.5 flex items-center gap-1.5"
          >
            <GraduationCap className="w-3.5 h-3.5 text-emerald-600" />
            Why this works
          </h4>
          <p className="text-sm text-gray-700 leading-relaxed">
            {whyThisWorks}
          </p>
        </div>
      )}

      {/* How to position yourself — only when expanded */}
      {isExpanded && positioningAdvice && positioningAdvice.length > 0 && (
        <div className="pt-3 border-t border-gray-100 mt-3">
          <h4
            style={{ fontFamily: 'var(--font-family-card)' }}
            className="text-sm font-bold text-gray-900 mb-2 flex items-center gap-1.5"
          >
            <Target className="w-3.5 h-3.5 text-amber-600" />
            How to position yourself
          </h4>
          <div className="space-y-2">
            {positioningAdvice.slice(0, 3).map((advice, index) => (
              <div key={index} className="flex gap-2.5">
                <span className="flex-shrink-0 w-5 h-5 rounded-full bg-gray-100 flex items-center justify-center text-xs font-semibold text-gray-600 mt-0.5">
                  {index + 1}
                </span>
                <p className="flex-1 text-sm text-gray-700 leading-relaxed">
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
