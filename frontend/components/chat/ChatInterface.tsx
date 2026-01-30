"use client";

import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useChat } from '../../hooks/useChat';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import MessageBubble from './MessageBubble';
import ChatInput from './ChatInput';
import TypingIndicator from './TypingIndicator';
import WelcomeCard from './WelcomeCard';
import LoadingSpinner from '../ui/LoadingSpinner';

interface ChatInterfaceProps {
  fileUploadTrigger?: File | null;
  sidebarCollapsed: boolean;
  onProfileUpdate?: (profile: Record<string, any>) => void;
  onSessionIdUpdate?: (sessionId: string) => void;
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({
  fileUploadTrigger,
  sidebarCollapsed,
  onProfileUpdate,
  onSessionIdUpdate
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

  const [inputValue, setInputValue] = useState('');
  const [hasMessages, setHasMessages] = useState(false);
  const [isTransitioning, setIsTransitioning] = useState(false);
  const [savedCompanyIds, setSavedCompanyIds] = useState<string[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Fetch user's saved companies - extracted to allow re-syncing on errors
  const fetchSavedCompanies = useCallback(async () => {
    if (!session?.access_token) return;

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/companies/saved`, {
        headers: {
          'Authorization': `Bearer ${session.access_token}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        const ids = (data.saved_companies || []).map((c: any) =>
          c.company_id || c.id || c.company_name || c.name
        );
        setSavedCompanyIds(ids);
      }
    } catch (error) {
      console.error('Error fetching saved companies:', error);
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

    console.log('DEBUG - messages:', messages);
    console.log('DEBUG - messages.length:', messages.length);
    console.log('DEBUG - userMessages.length:', userMessages.length);
    console.log('DEBUG - isTyping:', isTyping);
    console.log('DEBUG - hasUserInteraction:', hasUserInteraction);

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
      console.log('🔄 ChatInterface: Sending sessionId to parent:', sessionId);
      onSessionIdUpdate(sessionId);
    }
  }, [sessionId, onSessionIdUpdate]);

  // Handle file upload from sidebar
  useEffect(() => {
    if (fileUploadTrigger) {
      handleFileUpload(fileUploadTrigger);
    }
  }, [fileUploadTrigger]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (hasMessages) {
      scrollToBottom();
    }
  }, [messages, isTyping, hasMessages]);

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
    console.log('🔧 Edit message requested:', { messageId, newContent });

    // When user edits a message, send the new content as a fresh message
    // This is how ChatGPT/Claude work - editing regenerates the conversation
    await sendMessage(newContent);
  };

  const handleSaveCompany = async (company: any) => {
    console.log('💾 Save company:', company.name);

    // Check if user is authenticated
    if (!session?.access_token) {
      console.warn('User not authenticated - cannot save company');
      toast.warning('Login required', 'Please log in to save companies');
      return;
    }

    const companyId = company.id || company.name;
    const isCurrentlySaved = savedCompanyIds.includes(companyId);

    try {
      if (isCurrentlySaved) {
        // Unsave company
        const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/companies/saved/remove`, {
          method: 'DELETE',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${session.access_token}`
          },
          body: JSON.stringify({
            company_name: company.name,
            chat_id: sessionId || 'unknown',
            source: (company.source === 'llm' || company.source === 'llm_generated') ? 'llm' : 'db',
            company_id: (company.source === 'llm' || company.source === 'llm_generated') ? null : company.id
          })
        });

        if (response.ok) {
          setSavedCompanyIds(prev => prev.filter(id => id !== companyId));
          console.log('❌ Unsaved company:', company.name);
          toast.info('Company removed', `${company.name} removed from your list`);
        } else {
          const errorText = await response.text();
          // If company not found in DB, remove from local state to fix UI sync
          if (errorText.includes('not found')) {
            setSavedCompanyIds(prev => prev.filter(id => id !== companyId));
            toast.info('Company removed', `${company.name} removed from your list`);
          } else {
            // Other error - re-sync state and direct user to Saved section
            await fetchSavedCompanies();
            toast.warning('Manage in Saved', `${company.name} needs to be removed from your Saved section directly.`);
          }
        }
      } else {
        // Save company
        // Find the most recent user message to use as search context
        const userMessages = messages.filter(msg => msg.type === 'user');
        const lastUserMessage = userMessages[userMessages.length - 1];
        const searchQuery = lastUserMessage?.content || 'Company search';

        // ============================================================
        // SAVE COMPANY DATA FLOW (2026-01-22)
        // ============================================================
        // This data gets stored in Supabase `saved_companies.company_data`
        // and must include ALL tier fields for consistent badge display
        // in the Saved/Kanban view.
        //
        // DATA FLOW:
        // 1. /browse or /chat API returns company with tier fields
        // 2. User clicks Save → this saveData is sent to /api/companies/save
        // 3. Backend stores company_data as-is in Supabase
        // 4. When loaded, mappers.ts maps company_data → Company type
        // 5. OpportunityCardHeader passes tier fields to TierBadge
        // 6. TierBadge displays: "X role matches" or "X skill matches"
        //
        // CRITICAL: If a field is missing here, the Saved view badge
        // will show fallback text instead of the correct count.
        // ============================================================
        const saveData = {
          company_data: {
            // Basic company info
            name: company.name,
            industry: company.industry,
            location: company.location,
            company_type: company.company_type,
            size: company.size,
            description: company.description,
            website: company.website,
            employee_count: company.employee_count,
            match_reasons: company.match_reasons,
            positioning_advice: company.positioning_advice,
            relevance_score: company.relevance_score,
            // Tier fields - CRITICAL for consistent badge display
            // These determine the badge color and label in TierBadge.tsx
            tier: company.tier,                         // 'A', 'B', or 'C'
            tier_reason: company.tier_reason,           // e.g., "1 job using Python, Node.js" (shown in tooltip)
            is_verified: company.is_verified,
            has_matching_jobs: company.has_matching_jobs,
            matching_job_count: company.matching_job_count,
            matching_jobs: company.matching_jobs || [], // Actual job objects for kanban jobs section
            has_open_jobs: company.has_open_jobs,
            // Career Intelligence Matching fields (GPT 5.2)
            // These are used by TierBadge to show counts: "X role matches", "X skill matches"
            role_match_job_count: company.role_match_job_count,   // Tier A: jobs matching target_role
            skills_match_job_count: company.skills_match_job_count, // Tier B: jobs using resume_skills
            source: company.source,
            origin: company.origin || 'chat',
          },
          chat_id: sessionId || 'unknown',
          search_context: {
            query: searchQuery,
            intent: 'search_companies',
            origin: 'chat',
            filters: {}
          },
          status: 'interested',
          source: (company.source === 'llm' || company.source === 'llm_generated') ? 'llm' : 'db',
          company_id: (company.source === 'llm' || company.source === 'llm_generated') ? null : company.id
        };

        const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/companies/save`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${session.access_token}`
          },
          body: JSON.stringify(saveData)
        });

        if (response.ok) {
          const result = await response.json();
          if (result.action === 'updated') {
            // Company was already saved - just sync state
            await fetchSavedCompanies();
            toast.info('Already saved', `${company.name} is already in your Saved list.`);
          } else {
            // New save
            setSavedCompanyIds(prev => [...prev, companyId]);
            toast.success('Company saved', `${company.name} added to your list`);
          }
        } else {
          // Simple error handling
          console.error('Failed to save company:', await response.text());
          toast.error('Save failed', 'Could not save company. Please try again.');
        }
      }
    } catch (error) {
      console.error('Error saving/unsaving company:', error);
      toast.error('Error', 'An unexpected error occurred. Please try again.');
    }
  };

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center layout-background">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col h-screen relative layout-background">

      {/* Chat Messages Area - Only visible when there are messages */}
      {hasMessages && (
        <div className="flex-1 overflow-y-auto chat-messages-container chat-messages-enter">
          <div className="max-w-4xl mx-auto px-6 py-8">
            <div className="space-y-4">
              {messages.map((message, index) => {
                // Hide actions on the first bot message (welcome message)
                const isWelcomeMessage = index === 0 && message.type === 'bot';
                return (
                  <MessageBubble
                    key={message.id}
                    message={message}
                    isUser={message.type === 'user'}
                    showActions={!isWelcomeMessage}
                    onEditMessage={handleEditMessage}
                    onSaveCompany={handleSaveCompany}
                    savedCompanyIds={savedCompanyIds}
                    onSendMessage={(msg) => {
                      setInputValue(msg);
                      // Auto-send the message
                      setTimeout(() => {
                        sendMessage(msg);
                      }, 100);
                    }}
                    userInitial={userInitial}
                  />
                );
              })}
              
              {isTyping && (
                <div className="mt-8">
                  <TypingIndicator progress={progress} />
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>
        </div>
      )}

      {/* Perplexity-style Landing Page - Centered heading + input */}
      {!hasMessages && (
        <div className={`landing-page-container ${isTransitioning ? 'landing-transitioning' : ''}`}>
          <div className="landing-content">
            {/* Prominent heading - fades out during transition */}
            <div className={`landing-header-section ${isTransitioning ? 'landing-header-exit' : ''}`}>
              <h1 className="landing-heading">
                InterestInk
              </h1>
              <p className="landing-subtitle">
                Discover companies personalized for you
              </p>
            </div>

            {/* Chat input - slides down during transition */}
            <div className={`landing-input-container ${isTransitioning ? 'landing-input-exit' : ''}`}>
              <ChatInput
                value={inputValue}
                onChange={setInputValue}
                onSend={handleSend}
                onKeyPress={handleKeyPress}
                disabled={!sessionId || isTransitioning}
                isLarge={!isTransitioning}
                placeholder={
                  sessionId
                    ? "Who do you want to work with next?"
                    : "Initializing..."
                }
              />

              {/* Centered hint text - fades out during transition */}
              <div className={`landing-hint ${isTransitioning ? 'landing-hint-exit' : ''}`}>
                Try: "I'm a frontend developer interested in fintech startups" or "Show me companies in Amsterdam"
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Chat Input Positioning - Only for conversation mode */}
      {hasMessages && (
        <div className="absolute bottom-3 md:bottom-5 left-1/2 transform -translate-x-1/2 z-20 w-full max-w-4xl px-3 md:px-6 chat-input-enter">
          <div className="chat-input-backdrop absolute inset-0 -z-10 rounded-2xl" />
          <ChatInput
            value={inputValue}
            onChange={setInputValue}
            onSend={handleSend}
            onKeyPress={handleKeyPress}
            disabled={!sessionId}
            isLarge={false}
            placeholder={
              sessionId
                ? "Ask anything..."
                : "Initializing..."
            }
          />
        </div>
      )}

      {/* Removed old profile indicator - now handled in sidebar */}
    </div>
  );
};

export default ChatInterface;