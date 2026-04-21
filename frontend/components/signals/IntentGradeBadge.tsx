// frontend/components/signals/IntentGradeBadge.tsx

'use client';

import React from 'react';

interface IntentGradeBadgeProps {
  grade?: string;
  score?: number;
  signals?: string[];
  size?: 'xs' | 'sm';
}

const GRADE_CONFIG: Record<string, { label: string; bg: string; text: string; border: string }> = {
  A: { label: 'Actively hiring', bg: 'bg-emerald-50', text: 'text-emerald-700', border: 'border-emerald-100' },
  B: { label: 'Steady hiring', bg: 'bg-blue-50', text: 'text-blue-600', border: 'border-blue-100' },
  C: { label: 'Some activity', bg: 'bg-amber-50', text: 'text-amber-700', border: 'border-amber-100' },
};

function buildTooltip(grade: string, score?: number, signals?: string[]): string {
  const parts: string[] = [];
  if (score !== undefined && score !== null) {
    parts.push(`Activity score: ${score}/100`);
  }
  if (signals && signals.length > 0) {
    parts.push(signals[0]);
  }
  if (parts.length === 0) {
    return GRADE_CONFIG[grade]?.label || '';
  }
  return parts.join(' — ');
}

export default function IntentGradeBadge({ grade, score, signals, size = 'xs' }: IntentGradeBadgeProps) {
  if (!grade || !GRADE_CONFIG[grade]) return null;

  const config = GRADE_CONFIG[grade];
  const tooltip = buildTooltip(grade, score, signals);
  const sizeClass = size === 'xs' ? 'text-xs px-2 py-0.5' : 'text-xs px-2 py-1';

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md font-medium border font-card ${config.bg} ${config.text} ${config.border} ${sizeClass}`}
      title={tooltip}
    >
      <span className="font-bold">{grade}</span>
      <span>{config.label}</span>
    </span>
  );
}
