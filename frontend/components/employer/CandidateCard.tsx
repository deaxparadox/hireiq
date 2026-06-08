'use client';

import React, { useState } from 'react';
import { X, CheckCircle, AlertCircle, MinusCircle, Bot, ShieldCheck } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import SkipReasonDropdown from './SkipReasonDropdown';
import ArikaChatPanel from './ArikaChatPanel';

interface RequirementVerdict {
  requirement: string;
  verdict: 'full_match' | 'partial_match' | 'no_match';
  evidence: string;
}

interface CandidateBrief {
  candidate_hash: string;
  role_id: string;
  why_relevant: string;
  strengths: string[];
  risks: string[];
  trajectory_summary: string;
  motivation_signals: string;
  compensation_alignment: string;
  suggested_conversation_angle: string;
  requirement_match: RequirementVerdict[];
  match_score: number;
}

interface AnonymizedCandidate {
  candidate_hash: string;
  skills: string[];
  experience_years: number | null;
  seniority: string | null;
  location: string | null;
  languages: string[] | null;
  assessment_summary: string | null;
  industry: string | null;
  work_mode: string | null;
}

export interface CandidateCardData {
  candidate: AnonymizedCandidate;
  brief: CandidateBrief;
  score: number;
}

interface CandidateCardProps {
  data: CandidateCardData;
  index: number;
  onExpressInterest: (hash: string) => void;
  onSkip: (hash: string, reason: string) => void;
  onSave: (hash: string) => void;
  onAskArika: (hash: string) => void;
  isActioned?: boolean;
  isVerificationGated?: boolean;
}

function VerdictIcon({ verdict }: { verdict: RequirementVerdict['verdict'] }) {
  if (verdict === 'full_match')    return <CheckCircle size={13} className="text-green-500 shrink-0" />;
  if (verdict === 'partial_match') return <MinusCircle size={13} className="text-amber-500 shrink-0" />;
  return <AlertCircle size={13} className="text-muted-foreground shrink-0" />;
}

function compAlignmentStyle(text: string): { dot: string; label: string } {
  const lower = text.toLowerCase();
  if (lower.includes('within') || lower.includes('in range')) {
    return { dot: 'bg-green-500', label: 'text-green-700' };
  }
  if (lower.includes('above') || lower.includes('exceed') || lower.includes('over')) {
    return { dot: 'bg-amber-500', label: 'text-amber-700' };
  }
  if (lower.includes('below') || lower.includes('under')) {
    return { dot: 'bg-blue-400', label: 'text-blue-700' };
  }
  return { dot: 'bg-muted-foreground', label: 'text-muted-foreground' };
}

export default function CandidateCard({
  data,
  index,
  onExpressInterest,
  onSkip,
  onSave,
  onAskArika,
  isActioned = false,
  isVerificationGated = false,
}: CandidateCardProps) {
  const [showSkipDropdown, setShowSkipDropdown] = useState(false);
  const [showArikaChat, setShowArikaChat] = useState(false);
  const { candidate, brief, score } = data;
  const hash = candidate.candidate_hash;

  const label = String.fromCharCode(65 + index); // A, B, C...
  const candidateName = `Candidate ${label}`;

  const strengths = brief.strengths ?? [];
  const risks = brief.risks ?? [];
  const topSkills = (candidate.skills ?? []).slice(0, 5);
  const compAlignment = brief.compensation_alignment;
  const compStyle = compAlignment ? compAlignmentStyle(compAlignment) : null;

  const scoreColor =
    score >= 75 ? 'bg-green-100 text-green-800' :
    score >= 55 ? 'bg-amber-100 text-amber-800' :
    'bg-muted text-muted-foreground';

  return (
    <div className={cn(
      'bg-card border border-border rounded-xl overflow-hidden transition-opacity',
      isActioned && 'opacity-40 pointer-events-none',
    )}>
      {/* Header */}
      <div className="p-5">
        <div className="flex items-start justify-between gap-3 mb-4">
          <div className="flex items-center gap-3">
            <div className="flex items-center justify-center w-10 h-10 rounded-full bg-muted border border-border text-sm font-semibold text-muted-foreground shrink-0">
              {label}
            </div>
            <div>
              <p className="text-sm font-semibold text-foreground">{candidateName}</p>
              <div className="flex items-center gap-1.5 text-xs text-muted-foreground mt-0.5">
                {candidate.seniority && <span className="capitalize">{candidate.seniority}</span>}
                {candidate.location && <><span>·</span><span>{candidate.location}</span></>}
                {candidate.experience_years != null && <><span>·</span><span>{candidate.experience_years}y exp</span></>}
              </div>
            </div>
          </div>
          <span className={cn('text-xs font-semibold px-2.5 py-1 rounded-full shrink-0', scoreColor)}>
            {Math.round(score)}% match
          </span>
        </div>

        {/* Why relevant — always visible one-liner */}
        {brief.why_relevant && (
          <p className="text-xs text-muted-foreground italic mb-3 leading-relaxed">
            {brief.why_relevant}
          </p>
        )}

        {/* Skills */}
        {topSkills.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-4">
            {topSkills.map((s) => (
              <span key={s} className="text-xs bg-muted text-muted-foreground px-2 py-0.5 rounded-full">
                {s}
              </span>
            ))}
            {(candidate.skills ?? []).length > 5 && (
              <span className="text-xs text-muted-foreground self-center">
                +{candidate.skills.length - 5} more
              </span>
            )}
          </div>
        )}

        {/* Strengths + Risks in a 2-col grid */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {strengths.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1.5">Strengths</p>
              <ul className="flex flex-col gap-1">
                {strengths.slice(0, 3).map((s, i) => (
                  <li key={i} className="text-xs text-foreground flex gap-1.5">
                    <span className="text-green-500 shrink-0 mt-0.5">·</span>{s}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {risks.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1.5">Risks</p>
              <ul className="flex flex-col gap-1">
                {risks.slice(0, 3).map((r, i) => (
                  <li key={i} className="text-xs text-destructive flex gap-1.5">
                    <span className="shrink-0 mt-0.5">·</span>{r}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Comp alignment */}
        {compAlignment && compStyle && (
          <div className="mt-3 flex items-center gap-1.5">
            <span className="text-xs text-muted-foreground">Comp alignment</span>
            <span className={cn('w-2 h-2 rounded-full shrink-0', compStyle.dot)} />
            <span className={cn('text-xs font-medium', compStyle.label)}>{compAlignment}</span>
          </div>
        )}
      </div>

      {/* Requirement breakdown (collapsed detail) */}
      {(brief.requirement_match ?? []).length > 0 && (
        <div className="border-t border-border px-5 py-3 flex flex-col gap-1.5">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1">Requirement match</p>
          {brief.requirement_match.map((r, i) => (
            <div key={i} className="flex items-start gap-2">
              <VerdictIcon verdict={r.verdict} />
              <div className="min-w-0">
                <span className="text-xs font-medium text-foreground">{r.requirement}</span>
                {r.evidence && (
                  <span className="text-xs text-muted-foreground ml-1.5">— {r.evidence}</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="border-t border-border px-5 py-3 flex items-center gap-2">
        {isVerificationGated ? (
          <Button
            size="sm"
            variant="outline"
            disabled
            className="text-xs h-8 gap-1 opacity-60 cursor-not-allowed"
          >
            <ShieldCheck size={13} />
            Verify to connect
          </Button>
        ) : (
          <Button
            size="sm"
            onClick={() => onExpressInterest(hash)}
            className="text-xs h-8"
          >
            Express interest
          </Button>
        )}

        <Button
          size="sm"
          variant="outline"
          onClick={() => { onAskArika(hash); setShowArikaChat((v) => !v); }}
          className={cn('text-xs h-8 gap-1', showArikaChat && 'bg-primary/10 border-primary/30 text-primary')}
        >
          <Bot size={13} />
          Ask Arika
        </Button>

        <div className="relative ml-auto">
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setShowSkipDropdown((v) => !v)}
            className="text-xs h-8 text-muted-foreground gap-1"
          >
            <X size={13} />
            Skip
          </Button>
          {showSkipDropdown && (
            <SkipReasonDropdown
              onSelect={(reason) => { onSkip(hash, reason); setShowSkipDropdown(false); }}
              onCancel={() => setShowSkipDropdown(false)}
            />
          )}
        </div>
      </div>

      {/* Ask Arika chat panel */}
      {showArikaChat && (
        <div className="border-t border-border px-5 pb-4 pt-3">
          <ArikaChatPanel
            candidateHash={hash}
            roleId={brief.role_id}
            matchScore={score}
            matchedSkills={(brief.requirement_match ?? [])
              .filter((r) => r.verdict === 'full_match')
              .map((r) => r.requirement)}
            missingMustHaves={(brief.requirement_match ?? [])
              .filter((r) => r.verdict === 'no_match')
              .map((r) => r.requirement)}
            candidateData={{
              skills: candidate.skills,
              experience_years: candidate.experience_years,
              seniority: candidate.seniority,
              location: candidate.location,
              industry: candidate.industry,
              work_mode: candidate.work_mode,
              why_relevant: brief.why_relevant,
              strengths: brief.strengths,
              risks: brief.risks,
              suggested_conversation_angle: brief.suggested_conversation_angle,
            }}
            onClose={() => setShowArikaChat(false)}
          />
        </div>
      )}
    </div>
  );
}
