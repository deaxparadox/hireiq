'use client';

import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Star, Bookmark, MessageSquare, X, CheckCircle, AlertCircle, MinusCircle } from 'lucide-react';
import { cn } from '@/lib/utils';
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
  languages: string | null;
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
  onExpressInterest: (hash: string) => void;
  onSkip: (hash: string, reason: string) => void;
  onSave: (hash: string) => void;
  onAskArika: (hash: string) => void;
  isActioned?: boolean;
}

function VerdictIcon({ verdict }: { verdict: RequirementVerdict['verdict'] }) {
  if (verdict === 'full_match')    return <CheckCircle size={13} className="text-green-500 shrink-0" />;
  if (verdict === 'partial_match') return <MinusCircle size={13} className="text-amber-500 shrink-0" />;
  return <AlertCircle size={13} className="text-muted-foreground shrink-0" />;
}

function ScoreBadge({ score }: { score: number }) {
  const color =
    score >= 75 ? 'bg-green-100 text-green-800' :
    score >= 55 ? 'bg-amber-100 text-amber-800' :
    'bg-muted text-muted-foreground';
  return (
    <span className={cn('text-xs font-semibold px-2 py-0.5 rounded-full', color)}>
      {Math.round(score)}%
    </span>
  );
}

export default function CandidateCard({
  data,
  onExpressInterest,
  onSkip,
  onSave,
  onAskArika,
  isActioned = false,
}: CandidateCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [showSkipDropdown, setShowSkipDropdown] = useState(false);
  const [showArikaChat, setShowArikaChat] = useState(false);
  const { candidate, brief, score } = data;
  const hash = candidate.candidate_hash;

  const topSkills = (candidate.skills || []).slice(0, 5);
  const hasRisks = (brief.risks || []).length > 0;

  return (
    <div className={cn(
      'bg-card border border-border-light rounded-lg overflow-hidden transition-opacity',
      isActioned && 'opacity-50 pointer-events-none',
    )}>
      {/* Header */}
      <div className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <ScoreBadge score={score} />
              {candidate.seniority && (
                <span className="text-xs text-muted-foreground capitalize">{candidate.seniority}</span>
              )}
              {candidate.location && (
                <span className="text-xs text-muted-foreground">· {candidate.location}</span>
              )}
              {candidate.experience_years != null && (
                <span className="text-xs text-muted-foreground">· {candidate.experience_years}y exp</span>
              )}
            </div>
            <p className="text-sm text-foreground leading-snug">{brief.why_relevant}</p>
          </div>
        </div>

        {/* Skills */}
        {topSkills.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-3">
            {topSkills.map((s) => (
              <span key={s} className="text-xs bg-muted text-muted-foreground px-2 py-0.5 rounded-full">
                {s}
              </span>
            ))}
            {(candidate.skills || []).length > 5 && (
              <span className="text-xs text-muted-foreground self-center">
                +{candidate.skills.length - 5} more
              </span>
            )}
          </div>
        )}
      </div>

      {/* Expanded brief */}
      {expanded && (
        <div className="border-t border-border-light px-4 py-3 flex flex-col gap-3 text-sm">

          {(brief.strengths || []).length > 0 && (
            <div>
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1">Strengths</p>
              <ul className="flex flex-col gap-1">
                {brief.strengths.map((s, i) => (
                  <li key={i} className="flex items-start gap-1.5 text-foreground">
                    <span className="text-green-500 mt-0.5">·</span>{s}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {hasRisks && (
            <div>
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1">Watch-outs</p>
              <ul className="flex flex-col gap-1">
                {brief.risks.map((r, i) => (
                  <li key={i} className="flex items-start gap-1.5 text-foreground">
                    <span className="text-amber-500 mt-0.5">·</span>{r}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {brief.suggested_conversation_angle && (
            <div className="bg-muted/50 rounded-md px-3 py-2 text-xs text-muted-foreground">
              <span className="font-medium text-foreground">Opening angle: </span>
              {brief.suggested_conversation_angle}
            </div>
          )}

          {/* Requirement breakdown */}
          {(brief.requirement_match || []).length > 0 && (
            <div>
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1.5">
                Requirement breakdown
              </p>
              <div className="flex flex-col gap-1">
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
            </div>
          )}
        </div>
      )}

      {/* Actions */}
      <div className="border-t border-border-light px-4 py-2.5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-1">
          <button
            onClick={() => onExpressInterest(hash)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-primary text-primary-foreground text-xs font-medium rounded-md hover:bg-primary/90 transition-colors"
          >
            <Star size={13} />
            Express interest
          </button>

          <div className="relative">
            <button
              onClick={() => setShowSkipDropdown((v) => !v)}
              className="flex items-center gap-1 px-2.5 py-1.5 text-xs text-muted-foreground hover:text-foreground hover:bg-muted rounded-md transition-colors"
            >
              <X size={13} />
              Skip
            </button>
            {showSkipDropdown && (
              <SkipReasonDropdown
                onSelect={(reason) => { onSkip(hash, reason); setShowSkipDropdown(false); }}
                onCancel={() => setShowSkipDropdown(false)}
              />
            )}
          </div>

          <button
            onClick={() => onSave(hash)}
            className="p-1.5 text-muted-foreground hover:text-foreground hover:bg-muted rounded-md transition-colors"
            aria-label="Save for later"
          >
            <Bookmark size={14} />
          </button>

          <button
            onClick={() => { onAskArika(hash); setShowArikaChat((v) => !v); }}
            className={cn(
              'p-1.5 rounded-md transition-colors',
              showArikaChat
                ? 'bg-primary/10 text-primary'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted'
            )}
            aria-label="Ask Arika"
          >
            <MessageSquare size={14} />
          </button>
        </div>

        <button
          onClick={() => setExpanded((v) => !v)}
          className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          {expanded ? <><ChevronUp size={14} /> Less</> : <><ChevronDown size={14} /> Full brief</>}
        </button>
      </div>

      {/* Ask Arika chat panel */}
      {showArikaChat && (
        <div className="border-t border-border-light px-4 pb-4 pt-3">
          <ArikaChatPanel
            candidateHash={hash}
            roleId={brief.role_id}
            matchScore={score}
            matchedSkills={brief.requirement_match
              .filter((r) => r.verdict === 'full_match')
              .map((r) => r.requirement)}
            missingMustHaves={brief.requirement_match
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
