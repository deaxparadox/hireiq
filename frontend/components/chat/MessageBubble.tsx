"use client";

import React, { useState } from 'react';
import { Copy, Pencil, Check, X } from 'lucide-react';
import ActionBar from './ActionBar';
import MessageActions from './MessageActions';
import OpportunityCard from '../opportunities/OpportunityCard';
import type { Company, Message, PanelData } from '../../types';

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
        <button
          key={`suggestion-${match.index}`}
          onClick={() => onSendMessage?.(suggestion)}
          className="inline text-[var(--color-accent)] hover:text-[var(--color-accent-hover)]
            underline decoration-[var(--color-accent-light)] hover:decoration-[var(--color-accent)]
            decoration-1 underline-offset-2
            transition-colors duration-150 cursor-pointer"
        >
          {suggestion}
        </button>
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
          /* ── User message: Right-aligned bubble (Grok-style) ── */
          <div className="group/user flex flex-col items-end">
            {isEditing ? (
              <div className="w-full max-w-[80%] rounded-2xl px-4 py-3 border bg-[var(--color-card)]" style={{ borderColor: 'var(--landing-border)' }}>
                <textarea
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  className="w-full p-2 border border-[var(--color-border)] rounded-lg resize-none bg-[var(--color-card)]
                    focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/30 focus:border-[var(--color-accent)]
                    text-[14px] leading-relaxed"
                  style={{ color: 'var(--landing-text)' }}
                  rows={Math.max(2, editContent.split('\n').length)}
                  autoFocus
                />
                <div className="flex items-center gap-2 mt-2">
                  <button
                    onClick={() => {
                      if (editContent.trim() && editContent.trim() !== message.content) {
                        onEditMessage?.(message.id, editContent.trim());
                      }
                      setIsEditing(false);
                    }}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-white rounded-full text-xs font-medium hover:opacity-90 transition-opacity cursor-pointer"
                    style={{ backgroundColor: 'var(--landing-cta-bg)' }}
                  >
                    <Check className="w-3.5 h-3.5" />
                    Save
                  </button>
                  <button
                    onClick={() => {
                      setEditContent(message.content);
                      setIsEditing(false);
                    }}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-[var(--color-card)] text-[var(--color-text-secondary)]
                      rounded-lg text-xs font-medium hover:bg-[var(--color-background)] border border-[var(--color-border)] transition-colors cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              /* Display mode — right-aligned colored bubble */
              <div
                className="max-w-[80%] rounded-2xl px-4 py-2.5 text-[14px] leading-relaxed whitespace-pre-wrap"
                style={{
                  backgroundColor: 'var(--landing-cta-bg)',
                  color: 'var(--landing-cta-text, #fff)',
                }}
              >
                {message.content}
              </div>
            )}
            {/* User actions — small icons under the bubble */}
            {!isEditing && (
              <div className="flex items-center gap-0.5 mt-1 mr-0.5 opacity-0 group-hover/user:opacity-100 transition-opacity">
                <button
                  onClick={async () => {
                    await navigator.clipboard.writeText(message.content);
                    setCopied(true);
                    setTimeout(() => setCopied(false), 2000);
                  }}
                  className="p-1 rounded-md hover:bg-black/5 transition-colors cursor-pointer"
                  style={{ color: 'var(--landing-text-muted)' }}
                  title="Copy"
                >
                  {copied ? <Check className="w-3 h-3 text-green-500" /> : <Copy className="w-3 h-3" />}
                </button>
                <button
                  onClick={() => setIsEditing(true)}
                  className="p-1 rounded-md hover:bg-black/5 transition-colors cursor-pointer"
                  style={{ color: 'var(--landing-text-muted)' }}
                  title="Edit"
                >
                  <Pencil className="w-3 h-3" />
                </button>
              </div>
            )}
          </div>
        ) : (
          /* ── Bot message: Clean left-aligned text (Grok-style) ── */
          <div className="w-full">
            {/* Bot avatar row */}
            <div className="flex items-center gap-2 mb-2">
              <div className="flex-shrink-0 w-6 h-6 rounded-full flex items-center justify-center text-sm text-white" style={{ backgroundColor: 'var(--landing-cta-bg)' }}>
                🐱
              </div>
              <span className="text-[13px] font-semibold tracking-tight" style={{ color: 'var(--landing-text)' }}>Akira</span>
            </div>

            {/* Message content */}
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
                  <>
                    <div className="text-[14px] leading-[1.8] whitespace-pre-wrap break-words pb-1" style={{ color: 'var(--landing-text)' }}>
                      {renderClickableContent(mainContent)}
                    </div>

                    {message.panel_data && message.panel_data.companies && message.panel_data.companies.length > 0 && (
                      <div className="mt-4 space-y-3">
                        {message.panel_data.companies.map((company, idx) => (
                          <OpportunityCard
                            key={company.id || `${company.name}-${idx}`}
                            opportunity={company}
                            onSave={onSaveCompany}
                            isSaved={savedCompanyIds.includes(company.id || company.name)}
                            showGraphEnrich={message.panel_data?.features?.show_graph_enrich}
                          />
                        ))}
                      </div>
                    )}

                    {hasNextSteps && (
                      <div className="text-[14px] leading-[1.8] whitespace-pre-wrap break-words mt-4 pt-3 border-t border-[var(--color-border-light)]" style={{ color: 'var(--landing-text)' }}>
                        {renderClickableContent(nextSteps)}
                      </div>
                    )}

                    {hasSuggestions && (
                      <div className="text-[14px] leading-[1.8] whitespace-pre-wrap break-words mt-4" style={{ color: 'var(--landing-text)' }}>
                        {renderClickableContent(suggestions)}
                      </div>
                    )}
                  </>
                );
              })()}
            </>

            {/* Action bar */}
            {showActions && (
              <div className="relative z-10 flex items-center justify-between mt-3 pt-2.5 border-t border-[var(--color-border-light)]">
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