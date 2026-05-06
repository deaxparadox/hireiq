"use client";

import React, { useState } from 'react';
import { Copy, Pencil, Check, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import ActionBar from './ActionBar';
import MessageActions from './MessageActions';
import OpportunityCard from '../opportunities/OpportunityCard';
import type { Company, Message } from '../../types';

interface MessageBubbleProps {
  message: Message;
  isUser: boolean;
  showDivider?: boolean;
  showActions?: boolean;
  onEditMessage?: (messageId: number, newContent: string) => void;
  onDeleteMessage?: (messageId: number) => void;
  onSaveCompany?: (company: Company) => void;
  savedCompanyIds?: Array<string | number>;
  onSendMessage?: (message: string) => void;
  userInitial?: string;
}

const INITIAL_COMPANY_DISPLAY = 10;

const MessageBubble: React.FC<MessageBubbleProps> = ({
  message,
  isUser,
  showDivider = false,
  showActions = true,
  onEditMessage,
  onDeleteMessage,
  onSaveCompany,
  savedCompanyIds = [],
  onSendMessage,
  userInitial = 'U'
}) => {
  const [isEditing, setIsEditing] = useState(false);
  const [editContent, setEditContent] = useState(message.content);
  const [copied, setCopied] = useState(false);
  const [showAllCompanies, setShowAllCompanies] = useState(false);
  const bubbleShellClass = 'rounded-3xl border border-border/70 bg-card px-4 py-3.5 shadow-sm';

  // Parse text and make quoted suggestions clickable
  const renderClickableContent = (text: string) => {
    const quotePattern = /"([^"]+)"/g;
    const parts: (string | React.ReactElement)[] = [];
    let lastIndex = 0;
    let match;

    while ((match = quotePattern.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parts.push(text.slice(lastIndex, match.index));
      }
      const suggestion = match[1];
      parts.push(
        <Button
          variant="link"
          key={`suggestion-${match.index}`}
          onClick={() => onSendMessage?.(suggestion)}
          className="inline h-auto p-0 gap-0 rounded-none text-primary hover:text-primary-hover
            underline decoration-primary-light hover:decoration-primary
            decoration-1 underline-offset-2 whitespace-normal
            transition-colors duration-150 cursor-pointer text-inherit font-inherit"
        >
          {suggestion}
        </Button>
      );
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < text.length) {
      parts.push(text.slice(lastIndex));
    }

    return parts.length > 0 ? parts : text;
  };

  return (
    <div className="w-full animate-in fade-in slide-in-from-bottom-2 duration-300">
      {showDivider && (
        <div className="w-full h-px my-6 message-divider opacity-50" />
      )}

      <div className="group w-full select-text">
        {isUser ? (
          <div className="group/user flex flex-col items-end">
            {isEditing ? (
              <div className="w-full max-w-[82%] rounded-3xl border border-border/70 bg-card px-4 py-3 shadow-sm">
                <Textarea
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  className="w-full resize-none rounded-2xl border border-border bg-background p-3
                    focus-visible:ring-2 focus-visible:ring-primary/30 focus-visible:border-primary
                    text-[14px] leading-relaxed min-h-0 text-landing-text"
                  rows={Math.max(2, editContent.split('\n').length)}
                  autoFocus
                />
                <div className="flex items-center gap-2 mt-2">
                  <Button
                    size="sm"
                    onClick={() => {
                      if (editContent.trim() && editContent.trim() !== message.content) {
                        onEditMessage?.(message.id, editContent.trim());
                      }
                      setIsEditing(false);
                    }}
                    className="h-auto rounded-full bg-landing-cta-bg px-3 py-1.5 text-xs text-primary-foreground hover:opacity-90 cursor-pointer [&_svg]:size-auto"
                  >
                    <Check className="w-4 h-4" />
                    Save
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEditContent(message.content);
                      setIsEditing(false);
                    }}
                    className="h-auto rounded-full bg-card px-3 py-1.5 text-xs text-secondary-foreground
                      hover:bg-background cursor-pointer [&_svg]:size-auto"
                  >
                    <X className="w-4 h-4" />
                    Cancel
                  </Button>
                </div>
              </div>
            ) : (
              <div className="max-w-[82%] space-y-1.5">
                <div className="mr-1 flex items-center justify-end gap-2 text-[11px] font-medium text-muted-foreground">
                  <span>You</span>
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-foreground text-[11px] font-semibold text-background">
                    {userInitial}
                  </span>
                </div>
                <div
                  className="rounded-3xl rounded-br-md bg-primary px-4 py-3 text-[14px] leading-relaxed whitespace-pre-wrap text-primary-foreground shadow-sm"
                >
                  {message.content}
                </div>
              </div>
            )}

            {!isEditing && (
              <div className="mt-1 mr-1 flex items-center gap-1 opacity-0 transition-opacity group-hover/user:opacity-100">
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={async () => {
                    await navigator.clipboard.writeText(message.content);
                    setCopied(true);
                    setTimeout(() => setCopied(false), 2000);
                  }}
                  className="h-auto w-auto rounded-full p-1.5 text-landing-text-muted hover:bg-muted cursor-pointer [&_svg]:size-auto"
                  title="Copy"
                >
                  {copied ? <Check className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => setIsEditing(true)}
                  className="h-auto w-auto rounded-full p-1.5 text-landing-text-muted hover:bg-muted cursor-pointer [&_svg]:size-auto"
                  title="Edit"
                >
                  <Pencil className="w-4 h-4" />
                </Button>
              </div>
            )}
          </div>
        ) : (
          <div className={`w-full ${bubbleShellClass}`}>
            <div className="mb-3 flex items-center gap-2">
              <div className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full bg-landing-cta-bg text-[16px] text-primary-foreground">
                🐱
              </div>
              <span className="text-[13px] font-semibold tracking-tight text-landing-text">Akira</span>
            </div>

            <>
              {(() => {
                const nextStepsMarker = '🎯 Next Steps:';
                const suggestionMarker = '💡 What to try next:';
                const hasNextSteps = message.content.includes(nextStepsMarker);
                const hasSuggestions = message.content.includes(suggestionMarker);

                let mainContent = message.content;
                let nextSteps = '';
                let suggestions = '';

                if (hasNextSteps && hasSuggestions) {
                  const nextStepsIndex = message.content.indexOf(nextStepsMarker);
                  const suggestionsIndex = message.content.indexOf(suggestionMarker);
                  mainContent = message.content.substring(0, nextStepsIndex).trim();
                  nextSteps = message.content.substring(nextStepsIndex, suggestionsIndex).trim();
                  suggestions = message.content.substring(suggestionsIndex).trim();
                } else if (hasNextSteps) {
                  const nextStepsIndex = message.content.indexOf(nextStepsMarker);
                  mainContent = message.content.substring(0, nextStepsIndex).trim();
                  nextSteps = message.content.substring(nextStepsIndex).trim();
                } else if (hasSuggestions) {
                  const splitIndex = message.content.indexOf(suggestionMarker);
                  mainContent = message.content.substring(0, splitIndex).trim();
                  suggestions = message.content.substring(splitIndex).trim();
                }

                return (
                  <div className="space-y-4">
                    <div className="text-[14px] leading-7 whitespace-pre-wrap break-words text-landing-text">
                      {renderClickableContent(mainContent)}
                    </div>

                    {message.panel_data && message.panel_data.companies && message.panel_data.companies.length > 0 && (() => {
                      const allCompanies = message.panel_data.companies;
                      const visibleCompanies = showAllCompanies
                        ? allCompanies
                        : allCompanies.slice(0, INITIAL_COMPANY_DISPLAY);
                      const hiddenCount = allCompanies.length - visibleCompanies.length;
                      return (
                        <div className="space-y-3">
                          {visibleCompanies.map((company, idx) => (
                            <OpportunityCard
                              key={company.id || `${company.name}-${idx}`}
                              opportunity={company}
                              onSave={onSaveCompany}
                              isSaved={savedCompanyIds.includes(company.id || company.name)}
                              showGraphEnrich={message.panel_data?.features?.show_graph_enrich}
                              showMatchReasonsProminent
                              compact
                            />
                          ))}
                          {hiddenCount > 0 && (
                            <button
                              onClick={() => setShowAllCompanies(true)}
                              className="w-full py-2 text-sm text-muted-foreground hover:text-foreground border border-border/50 rounded-xl transition-colors"
                            >
                              Show {hiddenCount} more {hiddenCount === 1 ? 'company' : 'companies'}
                            </button>
                          )}
                        </div>
                      );
                    })()}

                    {hasNextSteps && (
                      <div className="border-t border-border-light pt-3 text-[14px] leading-7 whitespace-pre-wrap break-words text-landing-text">
                        {renderClickableContent(nextSteps)}
                      </div>
                    )}

                    {hasSuggestions && (
                      <div className="text-[14px] leading-7 whitespace-pre-wrap break-words text-landing-text">
                        {renderClickableContent(suggestions)}
                      </div>
                    )}
                  </div>
                );
              })()}
            </>

            {showActions && (
              <div className="relative z-10 mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border-light pt-3">
                <ActionBar
                  messageId={message.id}
                  messageContent={message.content}
                  isUser={isUser}
                />
                <MessageActions
                  messageId={message.id}
                  messageContent={message.content}
                  isUser={isUser}
                  onDeleteMessage={onDeleteMessage}
                />
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

// TD1-8: Memoize to prevent re-rendering unchanged messages in a virtualized list.
export default React.memo(MessageBubble);