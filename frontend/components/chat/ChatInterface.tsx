"use client";

import React, { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useChat } from '../../hooks/useChat';
import { useAuth } from '../../hooks/useAuth';
import { useProfileOptional } from '@/contexts/ProfileContext';
import { useCompanySave } from '../../hooks/useCompanySave';
import { useSavedCompanyIds } from '../../hooks/useSavedCompanyIds';
import { useToast } from '../ui/Toast';
import type { Company } from '../../types';
import { debugLog, debugWarn } from '../../lib/debugLog';
import { trackEvent } from '@/lib/analytics';
import { Virtuoso, VirtuosoHandle } from 'react-virtuoso';
import MessageBubble from './MessageBubble';
import ChatInput from './ChatInput';
import TypingIndicator from './TypingIndicator';
import { Spinner } from '../custom-ui/ios-spinner';
import { AkiraOnboarding } from '../voice/AkiraOnboarding';
import { useAkira } from '@/contexts/AkiraContext';
import { X } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface ChatInterfaceProps {
  fileUploadTrigger?: File | null;
  sidebarCollapsed: boolean;
  onSessionIdUpdate?: (sessionId: string) => void;
  onSendMessageRef?: (fn: (msg: string) => void) => void;
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({
  fileUploadTrigger,
  sidebarCollapsed,
  onSessionIdUpdate,
  onSendMessageRef
}) => {
  const profileCtx = useProfileOptional();

  const {
    messages,
    isTyping,
    isLoading,
    sessionId,
    progress,
    sendMessage,
    uploadFile
  } = useChat({
    onProfileExtracted: (fields) => profileCtx?.mergeLocal(fields),
  });

  const { session } = useAuth();
  const toast = useToast();

  // Extract user initial from session (email or name)
  const userInitial = useMemo((): string => {
    if (!session?.user) return 'U';
    // Try to get name from user metadata first
    const name = session.user.user_metadata?.name || session.user.user_metadata?.full_name;
    if (name && typeof name === 'string') {
      return name.charAt(0).toUpperCase();
    }
    // Fall back to email
    if (session.user.email) {
      return session.user.email.charAt(0).toUpperCase();
    }
    return 'U';
  }, [session?.user]);

  // Time-of-day greeting
  const greeting = useMemo((): string => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  }, []);

  // Extract first name from session metadata
  const userFirstName = useMemo((): string | null => {
    if (!session?.user) return null;
    const name = session.user.user_metadata?.name || session.user.user_metadata?.full_name;
    if (name && typeof name === 'string') {
      return name.split(' ')[0];
    }
    return null;
  }, [session?.user]);

  const [inputValue, setInputValue] = useState('');
  const [hasMessages, setHasMessages] = useState(false);
  const [isTransitioning, setIsTransitioning] = useState(false);
  const { savedCompanyIds, setSavedCompanyIds, refetchSavedCompanies: fetchSavedCompanies } = useSavedCompanyIds();
  const [isVoiceOpen, setIsVoiceOpen] = useState(false);
  const { voiceConsent, setVoiceConsent } = useAkira();

  const handleVoiceClick = useCallback(() => {
    setIsVoiceOpen(true);
    trackEvent('voice_session_started', { source: 'chat_input' });
  }, []);

  const [currentPromptIndex, setCurrentPromptIndex] = useState(0);

  useEffect(() => {
    if (hasMessages) return;
    const interval = setInterval(() => {
      setCurrentPromptIndex((prev) => (prev + 1) % EXAMPLE_PROMPTS.length);
    }, 6000);
    return () => clearInterval(interval);
  }, [hasMessages]);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const virtuosoRef = useRef<VirtuosoHandle>(null);



  // Track if we have messages or typing indicator - ignore initial assistant message
  useEffect(() => {
    const userMessages = messages.filter(msg => msg.type === 'user');
    const hasUserInteraction = userMessages.length > 0 || messages.length > 1 || isTyping;

    debugLog('DEBUG - messages:', messages);
    debugLog('DEBUG - messages.length:', messages.length);
    debugLog('DEBUG - userMessages.length:', userMessages.length);
    debugLog('DEBUG - isTyping:', isTyping);
    debugLog('DEBUG - hasUserInteraction:', hasUserInteraction);

    setHasMessages(hasUserInteraction);
  }, [messages.length, isTyping]);

  // Pass sessionId updates to parent
  useEffect(() => {
    if (onSessionIdUpdate && sessionId) {
      debugLog('🔄 ChatInterface: Sending sessionId to parent:', sessionId);
      onSessionIdUpdate(sessionId);
    }
  }, [sessionId, onSessionIdUpdate]);

  // Expose sendMessage to parent via callback ref
  useEffect(() => {
    if (onSendMessageRef) {
      onSendMessageRef(sendMessage);
    }
  }, [onSendMessageRef, sendMessage]);

  // Keep the streaming bubble pinned to the bottom: re-scroll whenever a new
  // message lands, the typing state flips, or the tail bot message grows.
  const lastChatItemKey = (() => {
    const last = messages[messages.length - 1];
    if (!last) return `t:${isTyping}`;
    return `${last.type}:${last.id}:${(last.content ?? '').length}:${isTyping}`;
  })();
  useEffect(() => {
    const id = window.setTimeout(() => {
      virtuosoRef.current?.scrollToIndex({
        index: 'LAST',
        behavior: 'smooth',
        align: 'end',
      });
    }, 50);
    return () => window.clearTimeout(id);
  }, [lastChatItemKey]);

  // Build combined items: messages + typing placeholder (if typing).
  // Drop bot messages that would render an empty card (no text and nothing
  // to show in the panel) — happens when the stream times out or finishes
  // with `panel_data: {}` and no accumulated text.
  const chatItems = React.useMemo(() => {
    const items: Array<{ type: 'message'; data: typeof messages[0] } | { type: 'typing' }> = [];
    for (const m of messages) {
      if (m.type === 'bot') {
        const hasText = (m.content ?? '').trim() !== '';
        const hasCompanies = (m.panel_data?.companies?.length ?? 0) > 0;
        if (!hasText && !hasCompanies) continue;
      }
      items.push({ type: 'message' as const, data: m });
    }
    const last = items[items.length - 1];
    const tailIsBotMessage = last?.type === 'message' && last.data.type === 'bot';
    if (isTyping && !tailIsBotMessage) {
      items.push({ type: 'typing' as const });
    }
    return items;
  }, [messages, isTyping]);

  const handleSend = useCallback(async () => {
    if (!inputValue.trim()) return;

    const messageToSend = inputValue;
    setInputValue('');

    // Trigger smooth transition animation when first message is sent
    if (!hasMessages && !isTransitioning) {
      setIsTransitioning(true);
      // Wait for animation to complete before showing messages
      setTimeout(() => {
        setHasMessages(true);
        setIsTransitioning(false);
      }, 400); // Match CSS transition duration
    }

    await sendMessage(messageToSend);
  }, [hasMessages, inputValue, isTransitioning, sendMessage]);

  const handleKeyPress = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  }, [handleSend]);

  const handleFileUpload = useCallback(async (file: File) => {
    // Set hasMessages to true when file is uploaded
    if (!hasMessages) {
      setHasMessages(true);
    }
    await uploadFile(file);
  }, [hasMessages, uploadFile]);

  // Handle file upload from sidebar
  useEffect(() => {
    if (fileUploadTrigger) {
      void handleFileUpload(fileUploadTrigger);
    }
  }, [fileUploadTrigger, handleFileUpload]);

  const handleEditMessage = useCallback(async (messageId: number, newContent: string) => {
    debugLog('🔧 Edit message requested:', { messageId, newContent });

    // When user edits a message, send the new content as a fresh message
    // This is how ChatGPT/Claude work - editing regenerates the conversation
    await sendMessage(newContent);
  }, [sendMessage]);

  // P3.3: Save logic extracted to shared useCompanySave hook (~80 lines deduped).
  const { toggleSaveCompany } = useCompanySave({
    savedCompanyIds,
    setSavedCompanyIds,
    fetchSavedCompanies,
    analyticsExtra: { source: 'chat' },
  });

  const handleSaveCompany = useCallback(async (company: Company) => {
    debugLog('💾 Save company:', company.name);

    // Auth gate stays here -- chat has its own UX around login prompts.
    if (!session?.access_token) {
      debugWarn('User not authenticated - cannot save company');
      toast.warning('Login required', 'Please log in to save companies');
      return;
    }

    // Build search context from the most recent user message.
    const userMessages = messages.filter((msg) => msg.type === 'user');
    const lastUserMessage = userMessages[userMessages.length - 1];
    const searchQuery = lastUserMessage?.content || 'Company search';

    await toggleSaveCompany(company, {
      origin: 'chat',
      chatId: sessionId || 'unknown',
      searchQuery,
      intent: 'search_companies',
    });
  }, [messages, session?.access_token, sessionId, toast, toggleSaveCompany]);


  const handleBubbleSendMessage = useCallback((msg: string) => {
    setInputValue(msg);
    setTimeout(() => { sendMessage(msg); }, 100);
  }, [sendMessage]);

  const virtuosoComponents = useMemo(() => ({
    Footer: () => <div className="pb-22" />,
  }), []);

  const virtuosoStyle = useMemo(() => ({ height: '100%' as const }), []);

  const renderChatItem = useCallback((index: number, item: typeof chatItems[number]) => {
    if (item.type === 'typing') {
      return (
        <div className="mx-auto mt-4 max-w-3xl px-4 sm:px-6 pb-2">
          <div className="w-full animate-in fade-in slide-in-from-bottom-2 duration-300">
            <div className="w-full rounded-3xl border border-border/70 bg-card px-4 py-3.5 shadow-sm">
              <div className="mb-3 flex items-center gap-2">
                <div className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full bg-landing-cta-bg text-[16px] text-primary-foreground">
                  🐱
                </div>
                <span className="text-[13px] font-semibold tracking-tight text-landing-text">Akira</span>
              </div>
              <TypingIndicator progress={progress} />
            </div>
          </div>
        </div>
      );
    }
    const message = item.data;
    const isWelcomeMessage = index === 0 && message.type === 'bot';
    return (
      <div className={`mx-auto max-w-3xl px-4 sm:px-6 ${index === 0 ? 'pt-6' : 'mt-4'}`}>
        <MessageBubble
          key={message.id || index}
          message={message}
          isUser={message.type === 'user'}
          showActions={!isWelcomeMessage}
          onEditMessage={handleEditMessage}
          onSaveCompany={handleSaveCompany}
          savedCompanyIds={savedCompanyIds}
          onSendMessage={handleBubbleSendMessage}
          userInitial={userInitial}
        />
      </div>
    );
  }, [handleBubbleSendMessage, handleEditMessage, handleSaveCompany, progress, savedCompanyIds, userInitial]);

  if (isLoading) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center layout-background gap-4 animate-fade-in">
        <Spinner size="xl" className="text-primary" />
        <p className="text-sm font-bold uppercase tracking-widest font-card text-foreground">
          Loading
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col h-screen relative layout-background">

      {/* Chat Messages Area - Only visible when there are messages */}
      {hasMessages && (
        <div className="flex-1 flex flex-col overflow-hidden chat-messages-container chat-messages-enter">
          {/* Scrollable messages area */}
          <div className="flex-1 min-h-0 overflow-hidden scrollbar-none">
              <Virtuoso
                ref={virtuosoRef}
                data={chatItems}
                followOutput="smooth"
                initialTopMostItemIndex={Math.max(0, chatItems.length - 1)}
                atBottomThreshold={600}
                itemContent={renderChatItem}
                components={virtuosoComponents}
                style={virtuosoStyle}
              />
          </div>

          {/* Input pinned at bottom — blends seamlessly with page */}
          <div className="z-20 flex-shrink-0 bg-background/92 backdrop-blur chat-input-enter">
            <div className="mx-auto max-w-4xl px-4 pt-3 pb-4 sm:px-6">
              <ChatInput
                value={inputValue}
                onChange={setInputValue}
                onSend={handleSend}
                onKeyPress={handleKeyPress}
                onVoiceClick={handleVoiceClick}
                disabled={!sessionId}
                isLarge={false}
                placeholder={
                  sessionId
                    ? "Ask anything..."
                    : "Initializing..."
                }
              />
            </div>
          </div>
        </div>
      )}

      {/* Perplexity-style Landing Page - Centered heading + input */}
      {!hasMessages && (
        <div className={`landing-page-container bg-background ${isTransitioning ? 'landing-transitioning' : ''}`}>
          <div className="landing-content w-full max-w-[760px] px-4">
            {/* Greeting + heading - fades out during transition */}
            <div className={`landing-header-section mb-8 ${isTransitioning ? 'landing-header-exit' : ''}`}>
              <p className="text-xl font-normal text-muted-foreground text-center">
                {greeting}{userFirstName ? `, ${userFirstName}` : ''}
              </p>
              <h1 className="landing-heading-explore text-foreground">
                What would you like to explore?
              </h1>
            </div>

            {/* Chat input - slides down during transition */}
            <div className={`landing-input-container ${isTransitioning ? 'landing-input-exit' : ''}`}>
              <ChatInput
                value={inputValue}
                onChange={setInputValue}
                onSend={handleSend}
                onKeyPress={handleKeyPress}
                onVoiceClick={handleVoiceClick}
                disabled={!sessionId || isTransitioning}
                isLarge={!isTransitioning}
                placeholder={
                  sessionId
                    ? "Who do you want to work with next?"
                    : "Initializing..."
                }
              />

              {/* Cycling Hint Section */}
              <div
                className={`landing-hint mt-8 ${isTransitioning ? 'landing-hint-exit' : ''}`}
              >
                <div className="flex items-center justify-center relative min-h-[28px] w-full">
                  {EXAMPLE_PROMPTS.map((prompt: string, idx: number) => (
                    <div
                      key={idx}
                      className={`absolute inset-0 flex items-center justify-center transition-all duration-700 ease-in-out ${
                        currentPromptIndex === idx
                          ? 'opacity-100 translate-y-0 pointer-events-auto'
                          : 'opacity-0 translate-y-2 pointer-events-none'
                      }`}
                    >
                      <span className="landing-hint-try mr-2.5">Try</span>
                      <Button
                        variant="ghost"
                        type="button"
                        onClick={() => setInputValue(prompt)}
                        className="h-auto p-0 rounded-none text-[16px] font-medium leading-5 hover:bg-transparent hover:text-primary transition-colors cursor-pointer whitespace-nowrap text-secondary-foreground"
                      >
                        &ldquo;{prompt}&rdquo;
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      <AnimatePresence>
        {isVoiceOpen && (
          <div className="fixed bottom-8 right-8 z-[100] flex flex-col items-end">
            <motion.div
              initial={{ opacity: 0, scale: 0.9, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.9, y: 20 }}
              className="p-6 rounded-[32px] bg-card/90 backdrop-blur-xl border border-white/50 shadow-[0_20px_50px_rgba(0,0,0,0.15)] w-80 flex flex-col items-center gap-4"
            >
              <div className="flex justify-between w-full items-center mb-2">
                <span className="text-[10px] font-bold uppercase tracking-widest text-primary">
                  Akira Voice Session
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => setIsVoiceOpen(false)}
                  className="h-auto w-auto p-1 hover:bg-black/5 rounded-full [&_svg]:size-auto"
                  aria-label="Close"
                >
                  <X className="w-4 h-4 text-muted-foreground" />
                </Button>
              </div>

              <div className="w-full">
                <AkiraOnboarding
                  onClose={() => setIsVoiceOpen(false)}
                  isCompact={true}
                  voiceConsent={voiceConsent}
                  onVoiceConsentChange={setVoiceConsent}
                />
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

    </div>
  );
};

const EXAMPLE_PROMPTS = [
  "I'm a frontend developer looking for remote jobs",
  "Show me software engineering jobs in Bangalore",
  "Find product manager roles in top tech companies",
  "What are the latest job openings at startups?",
  "Help me find entry-level data analyst jobs",
  "Show me companies hiring for AI/ML roles",
  "Find senior developer jobs with high salary packages",
  "What jobs match my profile and experience?",
  "Show me remote jobs with good work-life balance",
  "Find jobs in fintech companies hiring now",
  "What are the top companies hiring in my location?",
  "Help me prepare for a software engineering interview",
  "Show me internships for computer science students",
  "Find jobs that match my resume skills",
  "What are the fastest-growing companies hiring right now?"
];

export default React.memo(ChatInterface);