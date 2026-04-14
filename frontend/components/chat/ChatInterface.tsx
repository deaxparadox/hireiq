"use client";

import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Search, Sparkles, Building2 } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { useChat } from '../../hooks/useChat';
import { useAuth } from '../../hooks/useAuth';
import { useCompanySave } from '../../hooks/useCompanySave';
import { useToast } from '../ui/Toast';
import { debugLog, debugError, debugWarn } from '../../lib/debugLog';
import { trackEvent } from '@/lib/analytics';
import { apiClient } from '@/lib/apiClient';
import { Virtuoso, VirtuosoHandle } from 'react-virtuoso';
import MessageBubble from './MessageBubble';
import ChatInput from './ChatInput';
import TypingIndicator from './TypingIndicator';
import { Spinner } from '../ui/ios-spinner';
import { AkiraOnboarding } from '../voice/AkiraOnboarding';
import { X } from 'lucide-react';

interface ChatInterfaceProps {
  fileUploadTrigger?: File | null;
  sidebarCollapsed: boolean;
  onProfileUpdate?: (profile: Record<string, any>) => void;
  onSessionIdUpdate?: (sessionId: string) => void;
  onSendMessageRef?: (fn: (msg: string) => void) => void;
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({
  fileUploadTrigger,
  sidebarCollapsed,
  onProfileUpdate,
  onSessionIdUpdate,
  onSendMessageRef
}) => {
  const {
    messages,
    isTyping,
    isLoading,
    profile,
    sessionId,
    isReturningUser,
    progress,
    sendMessage,
    uploadFile
  } = useChat();

  const { session } = useAuth();
  const toast = useToast();

  // Extract user initial from session (email or name)
  const getUserInitial = (): string => {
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
  };
  const userInitial = getUserInitial();

  // Time-of-day greeting
  const getGreeting = (): string => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  // Extract first name from session metadata
  const getUserFirstName = (): string | null => {
    if (!session?.user) return null;
    const name = session.user.user_metadata?.name || session.user.user_metadata?.full_name;
    if (name && typeof name === 'string') {
      return name.split(' ')[0];
    }
    return null;
  };

  const [inputValue, setInputValue] = useState('');
  const [hasMessages, setHasMessages] = useState(false);
  const [isTransitioning, setIsTransitioning] = useState(false);
  const [savedCompanyIds, setSavedCompanyIds] = useState<Array<string | number>>([]);
  const [isVoiceOpen, setIsVoiceOpen] = useState(false);

  const handleVoiceClick = useCallback(() => {
    setIsVoiceOpen(true);
    trackEvent('voice_session_started', { source: 'chat_input' });
  }, []);

  // Landing page prompt cycling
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

  // Fetch user's saved companies - extracted to allow re-syncing on errors
  const fetchSavedCompanies = useCallback(async () => {
    if (!session?.access_token) return;

    try {
      const data: any = await apiClient('/api/companies/saved');
      // TD1-7: List endpoints return {data, count}.
      const list = data.data || [];
      const ids = list.map((c: any) => c.company_id || c.id || c.company_name || c.name);
      setSavedCompanyIds(ids);
    } catch (error) {
      debugError('Error fetching saved companies:', error);
    }
  }, [session?.access_token]);

  // Fetch saved companies when session becomes available
  useEffect(() => {
    if (session?.access_token) {
      fetchSavedCompanies();
    }
  }, [session?.access_token, fetchSavedCompanies]);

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

  // Pass profile updates to parent
  useEffect(() => {
    if (onProfileUpdate) {
      onProfileUpdate(profile);
    }
  }, [profile, onProfileUpdate]);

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

  // Handle file upload from sidebar
  useEffect(() => {
    if (fileUploadTrigger) {
      handleFileUpload(fileUploadTrigger);
    }
  }, [fileUploadTrigger]);

  // No manual scroll needed — followOutput handles everything since
  // the typing indicator is now part of the data array.

  // Build combined items: messages + typing placeholder (if typing)
  const chatItems = React.useMemo(() => {
    const items: Array<{ type: 'message'; data: typeof messages[0] } | { type: 'typing' }> = 
      messages.map(m => ({ type: 'message' as const, data: m }));
    if (isTyping) {
      items.push({ type: 'typing' as const });
    }
    return items;
  }, [messages, isTyping]);

  const handleSend = async () => {
    if (!inputValue.trim() || !sessionId) return;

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
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleFileUpload = async (file: File) => {
    // Set hasMessages to true when file is uploaded
    if (!hasMessages) {
      setHasMessages(true);
    }
    await uploadFile(file);
  };

  const handleEditMessage = async (messageId: number, newContent: string) => {
    debugLog('🔧 Edit message requested:', { messageId, newContent });

    // When user edits a message, send the new content as a fresh message
    // This is how ChatGPT/Claude work - editing regenerates the conversation
    await sendMessage(newContent);
  };

  // P3.3: Save logic extracted to shared useCompanySave hook (~80 lines deduped).
  const { toggleSaveCompany } = useCompanySave({
    savedCompanyIds,
    setSavedCompanyIds,
    fetchSavedCompanies,
    analyticsExtra: { source: 'chat' },
  });

  const handleSaveCompany = async (company: any) => {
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
  };


  if (isLoading) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center layout-background gap-4 animate-fade-in">
        <Spinner size="xl" className="text-[var(--color-accent)]" />
        <p className="text-sm font-bold text-gray-900 uppercase tracking-widest" style={{ fontFamily: 'var(--font-family-card)' }}>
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
            <div className="max-w-3xl mx-auto px-6 pt-8 h-full">
              <Virtuoso
                ref={virtuosoRef}
                data={chatItems}
                followOutput={() => 'smooth'}
                initialTopMostItemIndex={Math.max(0, chatItems.length - 1)}
                atBottomThreshold={150}
                itemContent={(index, item) => {
                  if (item.type === 'typing') {
                    return (
                      <div className="mt-6 pb-4">
                        <TypingIndicator progress={progress} />
                      </div>
                    );
                  }
                  const message = item.data;
                  const isWelcomeMessage = index === 0 && message.type === 'bot';
                  return (
                    <div className={index === 0 ? '' : 'mt-6'}>
                      <MessageBubble
                        key={message.id || index}
                        message={message}
                        isUser={message.type === 'user'}
                        showActions={!isWelcomeMessage}
                        onEditMessage={handleEditMessage}
                        onSaveCompany={handleSaveCompany}
                        savedCompanyIds={savedCompanyIds}
                        onSendMessage={(msg) => {
                          setInputValue(msg);
                          setTimeout(() => {
                            sendMessage(msg);
                          }, 100);
                        }}
                        userInitial={userInitial}
                      />
                    </div>
                  );
                }}
                components={{
                  Footer: () => <div className="pb-20" />,
                }}
                style={{ height: '100%' }}
              />
            </div>
          </div>

          {/* Input pinned at bottom — blends seamlessly with page */}
          <div className="flex-shrink-0 z-20 chat-input-enter" style={{ backgroundColor: 'var(--landing-bg)' }}>
            <div className="max-w-3xl mx-auto px-4 md:px-6 pb-4 md:pb-6 pt-3">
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
        <div className={`landing-page-container ${isTransitioning ? 'landing-transitioning' : ''}`}>
          {/* Decorative gradient orbs */}
          <div className={`landing-orbs ${isTransitioning ? 'landing-header-exit' : ''}`}>
            <div className="landing-orb landing-orb-1" />
            <div className="landing-orb landing-orb-2" />
            <div className="landing-orb landing-orb-3" />
          </div>

          <div className="landing-content">
            {/* Greeting + heading - fades out during transition */}
            <div className={`landing-header-section ${isTransitioning ? 'landing-header-exit' : ''}`}>
              <p className="landing-greeting">
                {getGreeting()}{getUserFirstName() ? `, ${getUserFirstName()}` : ''}
              </p>
              <h1 className="landing-heading-explore">
                <span className="bg-clip-text text-transparent bg-gradient-to-r from-[var(--color-text-primary)] via-gray-700 to-gray-500">
                  What would you like to explore?
                </span>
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

              {/* Enhanced Cycling Hint Section */}
              <div 
                className={`landing-hint ${isTransitioning ? 'landing-hint-exit' : ''}`}
                style={{ marginTop: '2rem' }}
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
                      <button
                        type="button"
                        onClick={() => setInputValue(prompt)}
                        className="text-[16px] text-gray-700 font-medium leading-5 hover:text-[var(--color-accent)] transition-colors cursor-pointer whitespace-nowrap"
                        style={{ color: 'var(--landing-text)' }}
                      >
                        &ldquo;{prompt}&rdquo;
                      </button>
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
              className="p-6 rounded-[32px] bg-white/90 backdrop-blur-xl border border-white/50 shadow-[0_20px_50px_rgba(0,0,0,0.15)] w-80 flex flex-col items-center gap-4"
            >
              <div className="flex justify-between w-full items-center mb-2">
                <span className="text-[10px] font-bold uppercase tracking-widest text-[#3b82f6]">
                  Akira Voice Session
                </span>
                <button 
                  onClick={() => setIsVoiceOpen(false)}
                  className="p-1 hover:bg-black/5 rounded-full transition-colors"
                >
                  <X className="w-4 h-4 text-gray-400" />
                </button>
              </div>

              <div className="w-full h-full min-h-[300px]">
                 <AkiraOnboarding onClose={() => setIsVoiceOpen(false)} isCompact={true} />
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Removed old profile indicator - now handled in sidebar */}
    </div>
  );
};

// Example prompts for the landing page 'Try' section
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

export default ChatInterface;