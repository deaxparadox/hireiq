// frontend/components/opportunities/IndustryFitBadge.tsx
// ============================================================
// INDUSTRY FIT BADGE (Week 1: Ontology-Powered Ranking)
// ============================================================
// Displays P→I (Profession to Industry) edge weight from ontology.
// Shows employment share percentage when graph_score > 0.
//
// Example: "35% industry fit" with tooltip "35% of Software Developers
//          work in Information Technology"
//
// Design follows TierBadge pattern for visual consistency.
// ============================================================

'use client';

import React from 'react';
import { TrendingUp } from 'lucide-react';

export interface IndustryFitBadgeInput {
  // P→I edge weight (0.0-1.0), e.g., 0.35 = 35% employment share
  graph_score?: number;
  // Human-readable explanation from backend
  // e.g., "35% of Software Developers work in Information"
  graph_why?: string;
}

export interface IndustryFitBadgeOutput {
  label: string;
  tooltip: string;
  show: boolean;
}

/**
 * Get badge configuration from graph ranking fields.
 *
 * DISPLAY RULES:
 * - Show only when graph_score > 0 (meaningful industry fit)
 * - Use percentage format for clarity (e.g., "35% industry fit")
 * - Tooltip provides full explanation from graph_why
 *
 * UI CONTRACT:
 * - Returns { show: false } if graph_score is missing/zero
 * - Never shows negative or invalid percentages
 */
export function getIndustryFitBadgeConfig(input: IndustryFitBadgeInput): IndustryFitBadgeOutput {
  const { graph_score, graph_why } = input;

  // Don't show if no score or score is 0
  if (!graph_score || graph_score <= 0) {
    return {
      label: '',
      tooltip: '',
      show: false,
    };
  }

  // Convert to percentage (round to avoid decimal weirdness)
  const percentage = Math.round(graph_score * 100);

  // Short label for badge
  const label = `${percentage}% industry fit`;

  // Use backend explanation if available, otherwise generate one
  const tooltip = graph_why || `${percentage}% employment share in this industry`;

  return {
    label,
    tooltip,
    show: true,
  };
}

/**
 * IndustryFitBadge component - displays P→I employment share.
 *
 * Visual design:
 * - Purple/violet color scheme (distinct from tier badges)
 * - TrendingUp icon to indicate data-driven insight
 * - Consistent sizing with other badges
 *
 * Usage:
 *   <IndustryFitBadge
 *     input={{ graph_score: 0.35, graph_why: "35% of..." }}
 *     size="xs"
 *   />
 */
export default function IndustryFitBadge({
  input,
  size = 'xs',
}: {
  input: IndustryFitBadgeInput;
  size?: 'xs' | 'sm';
}) {
  const config = getIndustryFitBadgeConfig(input);

  // Don't render if no meaningful score
  if (!config.show) {
    return null;
  }

  const sizeClass = size === 'xs'
    ? 'text-xs px-2 py-0.5'
    : 'text-xs px-2 py-1';

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md font-medium border bg-violet-50 text-violet-700 border-violet-100 ${sizeClass}`}
      style={{ fontFamily: 'var(--font-family-card)' }}
      title={config.tooltip}
    >
      <TrendingUp className="w-3 h-3" />
      {config.label}
    </span>
  );
}
