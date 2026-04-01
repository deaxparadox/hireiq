"use client";

import React, { useState } from 'react';
import { Copy, Pencil, Check, X } from 'lucide-react';
import ActionBar from './ActionBar';
import MessageActions from './MessageActions';
import InlineCompanyCard from './InlineCompanyCard';
import type { Company, Message, PanelData } from '../../types';

interface MessageBubbleProps {
  message: Message;
  isUser: boolean;
  showDivider?: boolean;
  showActions?: boolean;
  onEditMessage?: (messageId: number, newContent: string) => void;
  onDeleteMessage?: (messageId: number) => void;
  onSaveCompany?: (company: Company) => void;
  savedCompanyIds?: string[];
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

  // Parse text and make quoted suggestions clickable (Perplexity-style subtle links)
  const renderClickableContent = (text: string) => {
    // Match patterns like "show me more" or 'companies in Amsterdam' (quoted text)
    const quotePattern = /"([^"]+)"/g;
    const parts: (string | React.ReactElement)[] = [];
    let lastIndex = 0;
    let match;

    while ((match = quotePattern.exec(text)) !== null) {
      // Add text before the match
      if (match.index > lastIndex) {
        parts.push(text.slice(lastIndex, match.index));
      }

      // Add clickable suggestion - subtle underlined link style like Perplexity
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

    // Add remaining text
    if (lastIndex < text.length) {
      parts.push(text.slice(lastIndex));
    }

    return parts.length > 0 ? parts : text;
  };

  return (
    <div className="w-full animate-in fade-in slide-in-from-bottom-2 duration-300">
      {/* Divider between user question and bot answer */}
      {showDivider && (
        <div className="w-full h-px my-6 message-divider opacity-50" />
      )}

      <div className="group w-full">
        {/* Message Container - Claude-style layout */}
        {isUser ? (
          /* User message: Claude-style - avatar INSIDE the gray bar */
          <div className="group/user">
            {isEditing ? (
              /* Edit mode - same theme as landing */
              <div className="rounded-2xl px-4 py-3 border bg-[var(--color-card)]" style={{ borderColor: 'var(--landing-border)' }}>
                <div className="flex items-start gap-3">
                  <div className="flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold mt-0.5 shadow-sm text-white" style={{ backgroundColor: 'var(--landing-cta-bg)' }}>
                    {userInitial}
                  </div>
                  <div className="flex-1">
                    <textarea
                      value={editContent}
                      onChange={(e) => setEditContent(e.target.value)}
                      className="w-full p-2 border border-[var(--color-border)] rounded-lg resize-none bg-[var(--color-card)]
                        focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]/30 focus:border-[var(--color-accent)]
                        text-sm leading-relaxed"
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
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-white rounded-full text-xs font-medium hover:opacity-90 transition-opacity"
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
                          rounded-lg text-xs font-medium hover:bg-[var(--color-background)] border border-[var(--color-border)] transition-colors"
                      >
                        <X className="w-3.5 h-3.5" />
                        Cancel
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              /* Display mode - same theme as landing cards */
              <div className="rounded-2xl px-4 py-3 border bg-[var(--color-card)]" style={{ borderColor: 'var(--landing-border)' }}>
                <div className="flex items-center gap-3">
                  <div className="flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold shadow-sm text-white" style={{ backgroundColor: 'var(--landing-cta-bg)' }}>
                    {userInitial}
                  </div>
                  <div className="flex-1 text-sm leading-relaxed" style={{ color: 'var(--landing-text)' }}>
                    {message.content}
                  </div>
                </div>
              </div>
            )}
            {/* User message actions - Copy & Edit (right aligned) */}
            {!isEditing && (
              <div className="flex items-center justify-end gap-1 mt-1.5 mr-1 opacity-0 group-hover/user:opacity-100 transition-opacity">
                <button
                  onClick={async () => {
                    await navigator.clipboard.writeText(message.content);
                    setCopied(true);
                    setTimeout(() => setCopied(false), 2000);
                  }}
                  className="p-1.5 rounded-md hover:bg-black/5 transition-colors"
                  style={{ color: 'var(--landing-text-muted)' }}
                  title="Copy"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-green-500" /> : <Copy className="w-3.5 h-3.5" />}
                </button>
                <button
                  onClick={() => setIsEditing(true)}
                  className="p-1.5 rounded-md hover:bg-black/5 transition-colors"
                  style={{ color: 'var(--landing-text-muted)' }}
                  title="Edit"
                >
                  <Pencil className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
        ) : (
          /* Bot message - same theme as landing */
          <div className="w-full">
            {/* Bot avatar */}
            <div className="flex items-start gap-3 mb-2">
              <div className="flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-base shadow-sm text-white" style={{ backgroundColor: 'var(--landing-cta-bg)' }}>
                🐱
              </div>
              <span className="text-xs font-medium mt-1" style={{ color: 'var(--landing-text-muted)' }}>Akira</span>
            </div>
            {/* Bot message content with company cards */}
            <>
              {(() => {
                // Split message into: main content → next steps → suggestions
                // Next steps start with "🎯 Next Steps:"
                // Suggestions start with "💡 What to try next:"
                const nextStepsMarker = '🎯 Next Steps:';
                const suggestionMarker = '💡 What to try next:';

                const hasNextSteps = message.content.includes(nextStepsMarker);
                const hasSuggestions = message.content.includes(suggestionMarker);

                let mainContent = message.content;
                let nextSteps = '';
                let suggestions = '';

                if (hasNextSteps && hasSuggestions) {
                  // Has both next steps and suggestions
                  const nextStepsIndex = message.content.indexOf(nextStepsMarker);
                  const suggestionsIndex = message.content.indexOf(suggestionMarker);

                  mainContent = message.content.substring(0, nextStepsIndex).trim();
                  nextSteps = message.content.substring(nextStepsIndex, suggestionsIndex).trim();
                  suggestions = message.content.substring(suggestionsIndex).trim();
                } else if (hasNextSteps) {
                  // Has next steps but no suggestions
                  const nextStepsIndex = message.content.indexOf(nextStepsMarker);
                  mainContent = message.content.substring(0, nextStepsIndex).trim();
                  nextSteps = message.content.substring(nextStepsIndex).trim();
                } else if (hasSuggestions) {
                  // Has suggestions but no next steps (fallback to old behavior)
                  const splitIndex = message.content.indexOf(suggestionMarker);
                  mainContent = message.content.substring(0, splitIndex).trim();
                  suggestions = message.content.substring(splitIndex).trim();
                }

                return (
                  <>
                    {/* Main message - appears FIRST */}
                    <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text pb-1">
                      {renderClickableContent(mainContent)}
                    </div>

                    {/* Company Cards - shown AFTER main message */}
                    {message.panel_data && message.panel_data.companies && message.panel_data.companies.length > 0 && (
                      <div className="mt-4 space-y-3">
                        {message.panel_data.companies.map((company, idx) => (
                          <InlineCompanyCard
                            key={company.id || `${company.name}-${idx}`}
                            company={company}
                            onSave={onSaveCompany}
                            isSaved={savedCompanyIds.includes(company.id || company.name)}
                            showGraphEnrich={message.panel_data?.features?.show_graph_enrich}
                          />
                        ))}
                      </div>
                    )}

                    {/* Next Steps - shown AFTER company cards */}
                    {hasNextSteps && (
                      <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text mt-4 pt-3 border-t border-[var(--color-border-light)]">
                        {renderClickableContent(nextSteps)}
                      </div>
                    )}

                    {/* Suggestions - shown LAST */}
                    {hasSuggestions && (
                      <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text mt-4">
                        {renderClickableContent(suggestions)}
                      </div>
                    )}
                  </>
                );
              })()}
            </>

            {/* Bottom Actions Row with smooth reveal - Bot messages only, hidden for welcome message */}
            {showActions && (
              <div className="flex items-center justify-between mt-3 opacity-0 group-hover:opacity-100 transition-all duration-300 ease-out translate-y-1 group-hover:translate-y-0">
                {/* Left side - Share, Export, Rewrite */}
                <ActionBar
                  messageId={message.id}
                  messageContent={message.content}
                  isUser={isUser}
                />

                {/* Right side - Thumbs, Copy, Menu */}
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