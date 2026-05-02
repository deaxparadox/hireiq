import { useState, useEffect, useRef } from 'react';
import { debugLog, debugError, debugWarn } from '../lib/debugLog';
import { trackEvent } from '@/lib/analytics';
import { apiClient, ApiError } from '@/lib/apiClient';
import { API_URL } from '@/lib/config';
import { useAuth } from './useAuth';
import type {
  Message,
  PanelData,
  ProfileData,
  ProgressEvent,
  ChatState,
  Company,
} from '../types';

// P2.4: Centralised storage keys -- previously scattered across 6+ places.
// Using STORAGE_KEYS ensures handleNewChat and other cleanups touch the
// same set, no more orphaned entries.
export const STORAGE_KEYS = {
  sessionId: 'career_advisor_session',         // localStorage
  chatSessionState: 'chat_session_state',      // sessionStorage
  forceNewChat: 'force_new_chat',              // sessionStorage
  // Legacy keys still cleaned up by handleNewChat; not written by current code:
  legacyChatMessages: 'chat_messages',
  legacyChatArtifacts: 'chat_artifacts',
} as const;

// P2.4: Bound the message buffer to prevent unbounded sessionStorage growth.
// Conversations with hundreds of turns previously persisted everything,
// causing the storage quota to eventually fill up and break new saves.
// Keep the most recent N messages; older ones drop out of persistence
// (the user can still see them in-memory until the page reloads).
const MAX_PERSISTED_MESSAGES = 200;

interface StoredChatBootstrap {
  messages: Message[];
  sessionId: string | null;
  nextMessageId: number;
  hasStoredState: boolean;
}

const getStoredChatBootstrap = (): StoredChatBootstrap => {
  if (typeof window === 'undefined') {
    return { messages: [], sessionId: null, nextMessageId: 1, hasStoredState: false };
  }

  const forceNewChat = sessionStorage.getItem(STORAGE_KEYS.forceNewChat);
  if (forceNewChat === 'true') {
    sessionStorage.removeItem(STORAGE_KEYS.forceNewChat);
    localStorage.removeItem(STORAGE_KEYS.sessionId);
    sessionStorage.removeItem(STORAGE_KEYS.chatSessionState);
    return { messages: [], sessionId: null, nextMessageId: 1, hasStoredState: false };
  }

  let restoredMessages: Message[] = [];
  let restoredSessionId: string | null = null;

  try {
    const savedState = sessionStorage.getItem(STORAGE_KEYS.chatSessionState);
    if (savedState) {
      const sessionState = JSON.parse(savedState);
      const lastActivity = new Date(sessionState.lastActivity);
      const now = new Date();
      const isRecentSession = !Number.isNaN(lastActivity.getTime()) && now.getTime() - lastActivity.getTime() < 30 * 60 * 1000;

      if (isRecentSession) {
        restoredMessages = (sessionState.messages || []).map((msg: Message) => {
          if (msg.panel_data) {
            const { panel_data, ...messageWithoutPanel } = msg;
            return messageWithoutPanel;
          }
          return msg;
        });
        restoredSessionId = sessionState.sessionId || null;
      }
    }
  } catch (error) {
    debugError('Error bootstrapping chat session state:', error);
  }

  const localSessionId = localStorage.getItem(STORAGE_KEYS.sessionId);
  const nextSessionId = restoredSessionId || localSessionId;
  const nextMessageId = restoredMessages.length > 0
    ? Math.max(...restoredMessages.map((m) => m.id)) + 1
    : 1;

  return {
    messages: restoredMessages,
    sessionId: nextSessionId,
    nextMessageId,
    hasStoredState: Boolean(nextSessionId || restoredMessages.length),
  };
};

interface UseChatOptions {
  onProfileExtracted?: (fields: Record<string, unknown>) => void;
}

export const useChat = (options?: UseChatOptions) => {
  const { session, loading: authLoading } = useAuth();
  const [initialBootstrap] = useState<StoredChatBootstrap>(() => getStoredChatBootstrap());

  const progressEventSourceRef = useRef<EventSource | null>(null);
  // Core state
  const [messages, setMessages] = useState<Message[]>(initialBootstrap.messages);
  const [isTyping, setIsTyping] = useState(false);
  const [isLoading, setIsLoading] = useState(!initialBootstrap.hasStoredState);
  const [sessionId, setSessionId] = useState<string | null>(initialBootstrap.sessionId);
  const [isReturningUser, setIsReturningUser] = useState(false);
  const [checkingExistingSession, setCheckingExistingSession] = useState(initialBootstrap.hasStoredState);

  // Real-time progress from backend SSE
  const [progress, setProgress] = useState<ProgressEvent | null>(null);

  // Use a ref to track next message ID (persists across renders and filtering)
  const nextMessageId = useRef(initialBootstrap.nextMessageId);

  // Track if we're in initial load vs active conversation
  const [hasInitialized, setHasInitialized] = useState(false);

  // P2.4: Save messages to sessionStorage with a bounded buffer.
  // Long conversations were filling sessionStorage indefinitely; we now
  // persist only the most recent MAX_PERSISTED_MESSAGES.
  useEffect(() => {
    if (messages.length > 0) {
      const persistedMessages = messages.length > MAX_PERSISTED_MESSAGES
        ? messages.slice(-MAX_PERSISTED_MESSAGES)
        : messages;
      const sessionState = {
        messages: persistedMessages,
        sessionId: sessionId,
        lastActivity: new Date().toISOString(),
        // Mark when we truncated so a future restore can show "earlier messages elided".
        truncated: messages.length > MAX_PERSISTED_MESSAGES,
      };

      try {
        sessionStorage.setItem(STORAGE_KEYS.chatSessionState, JSON.stringify(sessionState));
      } catch (err) {
        // QuotaExceededError can still happen with very large messages;
        // fall back to dropping older messages aggressively.
        debugWarn('chat sessionStorage quota -- truncating to 50 messages');
        try {
          sessionStorage.setItem(
            STORAGE_KEYS.chatSessionState,
            JSON.stringify({ ...sessionState, messages: messages.slice(-50) }),
          );
        } catch (err2) {
          debugError('Failed to persist chat session state even after truncation:', err2);
        }
      }

      debugLog('Saved session state:', {
        messages: messages.length,
        persisted: persistedMessages.length,
        sessionId,
      });
    }
  }, [messages, sessionId]);

  // P2.4: Cleanup the SSE connection when the hook unmounts. Previously the
  // module-level EventSource could remain open forever if the component
  // tree was torn down mid-stream.
  useEffect(() => {
    return () => {
      if (progressEventSourceRef.current) {
        progressEventSourceRef.current.close();
        progressEventSourceRef.current = null;
      }
    };
  }, []);

  // Wait for auth to resolve before initializing conversation
  const hasInitializedRef = useRef(false);
  useEffect(() => {
    if (authLoading || hasInitializedRef.current) return;
    hasInitializedRef.current = true;

    if (typeof window !== 'undefined' && localStorage.getItem(STORAGE_KEYS.sessionId)) {
      setCheckingExistingSession(true);
    }
    initializeConversation();
  }, [authLoading]);

  useEffect(() => {
    if (sessionId && typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEYS.sessionId, sessionId);
    }
  }, [sessionId]);

  // NEW: Session validation function
  const validateCurrentSession = async (threadId: string): Promise<boolean> => {
    try {
      debugLog('Validating session:', threadId);
      
      const result = await apiClient<{ valid: boolean }>('/api/session/validate', {
        method: 'POST',
        body: JSON.stringify({ thread_id: threadId }),
      });
      debugLog('Session validation result:', result);
      
      return result.valid === true;
    } catch (error) {
      debugWarn('Session validation failed:', error);
      return false;
    }
  };

  interface InteractionError {
    status?: number;
    detail?: {
      error?: string;
      requires_refresh?: boolean;
    };
  }

  // NEW: Handle user interaction errors with session recovery
  const handleInteractionError = async (error: InteractionError): Promise<boolean> => {
    debugLog('Handling interaction error:', error);
    if (error.status === 422 && error.detail?.error === 'session_invalid') {
      debugLog('Session invalid, attempting recovery...');
      if (error.detail?.requires_refresh) {
        debugLog('Session expired, refreshing conversation...');
        
        // Clear session storage and reinitialize
        sessionStorage.removeItem(STORAGE_KEYS.chatSessionState);
        localStorage.removeItem(STORAGE_KEYS.sessionId);
        
        // Reinitialize conversation
        await initializeConversation();
        
        // Show user-friendly message
        const errorMessage: Message = {
          id: nextMessageId.current++,
          type: 'bot',
          content: '🔄 Session expired. I\'ve refreshed our conversation. Please try your action again.'
        };
        setMessages(prev => [...prev, errorMessage]);
        
        return true; // Indicates recovery attempted
      }
    }
    
    return false; // No recovery possible
  };

  // Load session state from sessionStorage (simplified for inline display)
  const loadSessionFromStorage = (): Message[] => {
    debugLog('Loading session from storage...');
    const restored = getStoredChatBootstrap().messages;
    debugLog('Restored session messages:', restored.length);
    return restored;
  };

  // PRESERVED: Your helper functions
  const filterProfile = (rawProfile: Record<string, unknown>): ProfileData => {
    const filteredProfile: ProfileData = {};
    const excludeFields = ['extraction_metadata', 'skills_categorized'];

    for (const [key, value] of Object.entries(rawProfile)) {
      if (excludeFields.includes(key)) continue;
      if (value === null || value === undefined || value === '') continue;
      if (typeof value === 'object' && !Array.isArray(value)) continue;
      // Type assertion safe here as we filter out non-primitive values above
      filteredProfile[key] = value as string | number | undefined;
    }

    return filteredProfile;
  };

  // PRESERVED: Your complete initializeConversation function
  const initializeConversation = async () => {
    // When unauthenticated, skip the API call and go straight to the fallback path
    if (!session?.access_token) {
      debugLog('No auth session — skipping /chat/initialize API call');
      const restoredMessages = loadSessionFromStorage();
      if (restoredMessages.length > 1) {
        setMessages(restoredMessages);
        const maxId = Math.max(...restoredMessages.map(m => m.id));
        nextMessageId.current = maxId + 1;
      } else {
        setMessages([{
          id: nextMessageId.current++,
          type: 'bot',
          content: "Hey there! I'm Akira\n\nI find companies in the Netherlands where you can actually get hired - visa sponsorship, culture fit, the works. Save them, and I'll show you matching jobs and who to contact.\n\nWhat industry are you interested in?"
        }]);
      }

      const newSessionId = Math.random().toString(36).substring(2) + Date.now().toString(36);
      setSessionId(newSessionId);
      setIsLoading(false);
      setHasInitialized(true);
      return;
    }

    try {
      debugLog('Initializing conversation...');
      let existingSessionId = null;
      if (typeof window !== 'undefined') {
        existingSessionId = localStorage.getItem(STORAGE_KEYS.sessionId);
      }
      debugLog('Existing session from localStorage');

      const data = await apiClient<{
        is_returning: boolean;
        message: string;
        session_id: string;
        profile?: Record<string, unknown>;
        last_interaction?: string;
      }>('/chat/initialize', {
        method: 'POST',
        body: JSON.stringify({ session_id: existingSessionId }),
      });
      debugLog('Initialization response');

      setIsReturningUser(data.is_returning);

      // Use the greeting from backend - it always has the latest welcome message
      const greeting = data.message;

      // Try to restore session state from sessionStorage (inline display - no panel/artifact restoration)
      const restoredMessages = loadSessionFromStorage();

      if (restoredMessages.length > 1) { // More than just greeting
        debugLog('Restoring session state with', restoredMessages.length, 'messages');
        setMessages(restoredMessages);

        // Sync nextMessageId to avoid ID conflicts with restored messages
        const maxId = Math.max(...restoredMessages.map(m => m.id));
        nextMessageId.current = maxId + 1;
        debugLog('Synced nextMessageId after restoring messages');
      } else {
        setMessages([{
          id: nextMessageId.current++,
          type: 'bot',
          content: greeting
        }]);
      }

      setSessionId(data.session_id);

      if (data.profile && Object.keys(data.profile).length > 0) {
        options?.onProfileExtracted?.(filterProfile(data.profile));
      }

      if (data.is_returning && data.last_interaction) {
        debugLog('Returning user, last seen');
      }

    } catch (error) {
      debugError('Error initializing conversation:', error);
      if (typeof window !== 'undefined') {
        localStorage.removeItem(STORAGE_KEYS.sessionId);
      }

      // Use the new welcome message even in error case
      // Try to restore session state from sessionStorage (error case)
      const restoredMessages = loadSessionFromStorage();
      if (restoredMessages.length > 1) {
        debugLog('Restoring session state (error case) with', restoredMessages.length, 'messages');
        setMessages(restoredMessages);

        // Sync nextMessageId to avoid ID conflicts with restored messages
        const maxId = Math.max(...restoredMessages.map(m => m.id));
        nextMessageId.current = maxId + 1;
        debugLog('Synced nextMessageId after restoring messages (error case)');
      } else {
        setMessages([{
          id: nextMessageId.current++,
          type: 'bot',
          content: "Hey there! I'm Akira\n\nI find companies in the Netherlands where you can actually get hired - visa sponsorship, culture fit, the works. Save them, and I'll show you matching jobs and who to contact.\n\nWhat industry are you interested in?"
        }]);
      }

      const newSessionId = Math.random().toString(36).substring(2) + Date.now().toString(36);
      setSessionId(newSessionId);
    } finally {
      setIsLoading(false);
      // Mark initialization as complete (both success and error cases)
      setHasInitialized(true);
    }
  };

  // Helper function to connect to SSE progress stream
  const connectProgressStream = (currentSessionId: string) => {
    // Clean up any existing connection
    if (progressEventSourceRef.current) {
      progressEventSourceRef.current.close();
      progressEventSourceRef.current = null;
    }

    // Reset progress state
    setProgress(null);

    try {
      const sseUrl = `${API_URL}/chat/progress/${currentSessionId}`;
      debugLog('Connecting to SSE progress stream');

      progressEventSourceRef.current = new EventSource(sseUrl);

      progressEventSourceRef.current.onmessage = (event) => {
        try {
          const progressData: ProgressEvent = JSON.parse(event.data);
          debugLog('Progress event:', progressData.type);

          if (progressData.type === 'progress') {
            setProgress(progressData);
          } else if (progressData.type === 'complete') {
            debugLog('Progress stream complete');
            setProgress(null);
            if (progressEventSourceRef.current) {
              progressEventSourceRef.current.close();
              progressEventSourceRef.current = null;
            }
          }
          // Ignore 'ping' events - they're just keepalives
        } catch (err) {
          debugError('Error parsing progress event:', err);
        }
      };

      progressEventSourceRef.current.onerror = (error) => {
        debugLog('SSE connection closed or error');
        if (progressEventSourceRef.current) {
          progressEventSourceRef.current.close();
          progressEventSourceRef.current = null;
        }
      };

    } catch (err) {
      debugError('Failed to connect to progress stream:', err);
    }
  };

  // MODIFIED: Your sendMessage function with panel_data detection and SSE progress
  const sendMessage = async (content: string) => {
    if (!content.trim() || !sessionId) return;

    const userMessage: Message = {
      id: nextMessageId.current++,
      type: 'user',
      content: content
    };

    setMessages(prev => [...prev, userMessage]);
    setIsTyping(true);

    // Connect to SSE progress stream BEFORE sending the message
    // This ensures we catch all progress events from the start
    connectProgressStream(sessionId);

    try {
      debugLog('Sending message');
      const data = await apiClient<{
        message: string;
        panel_data?: PanelData;
        extracted_fields?: Record<string, unknown>;
      }>('/api/v2/chat', {
        // ROLLBACK: change back to '/chat' if v2 has issues
        method: 'POST',
        body: JSON.stringify({
          message: userMessage.content,
          thread_id: sessionId,
        }),
      });
      debugLog('Response from backend');

      // Create bot message with panel_data for inline display
      let botMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: data.message,
        panel_data: data.panel_data // Attach panel_data directly to message
      };

      // Log if companies are included for inline display
      if (data.panel_data && data.panel_data.action === 'show_companies') {
        debugLog('Companies will display inline:', data.panel_data.companies?.length);
      }

      // Add new message to conversation (keep all previous messages including company cards)
      setMessages(prev => [...prev, botMessage]);

      // Analytics: chat message sent (no PII - only length)
      trackEvent('chat_message_sent', { message_length: content.trim().length });
      if (data.panel_data?.companies?.length) {
        trackEvent('companies_viewed', { companies_count: data.panel_data.companies.length });
      }

      if (data.extracted_fields && Object.keys(data.extracted_fields).length > 0) {
        debugLog('Silently extracted fields');
        const filteredExtracted = filterProfile(data.extracted_fields);
        options?.onProfileExtracted?.(filteredExtracted);
      }
      
    } catch (error) {
      debugError('Error sending message:', error);
      const is429 = error instanceof ApiError && error.status === 429;
      const retryAfter = is429 ? error.retryAfter : undefined;
      const errorMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: is429
          ? `You're sending messages too quickly. Please wait ${retryAfter ?? 60} seconds and try again.`
          : `Sorry, I'm having trouble connecting to the server. Error: ${error instanceof Error ? error.message : 'Unknown error'}`
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsTyping(false);
      // Clean up SSE connection (it should have closed itself, but ensure cleanup)
      setProgress(null);
      if (progressEventSourceRef.current) {
        progressEventSourceRef.current.close();
        progressEventSourceRef.current = null;
      }
    }
  };

  // NEW: File upload function for CV/resume
  const uploadFile = async (file: File) => {
    if (!sessionId) return;

    const formData = new FormData();
    formData.append('file', file);
    formData.append('session_id', sessionId);

    try {
      setIsTyping(true);
      debugLog('Uploading file:', file.name);
      
      // Add user message indicating file upload
      const userMessage: Message = {
        id: nextMessageId.current++,
        type: 'user',
        content: `📎 Uploaded: ${file.name}`
      };
      setMessages(prev => [...prev, userMessage]);

      const data = await apiClient<{
        message: string;
        extracted_fields?: Record<string, unknown>;
      }>('/chat/upload', {
        method: 'POST',
        body: formData,
      });
      debugLog('File upload response');

      const botMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: data.message
      };

      setMessages(prev => [...prev, botMessage]);
      
      if (data.extracted_fields) {
        const filteredExtracted = filterProfile(data.extracted_fields);
        options?.onProfileExtracted?.(filteredExtracted);
      }

    } catch (error) {
      debugError('Error uploading file:', error);
      const is429 = error instanceof ApiError && error.status === 429;
      const retryAfter = is429 ? error.retryAfter : undefined;
      const errorMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: is429
          ? `You're uploading too frequently. Please wait ${retryAfter ?? 60} seconds and try again.`
          : `Sorry, I couldn't process your file. Error: ${error instanceof Error ? error.message : 'Unknown error'}`
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsTyping(false);
    }
  };

  return {
    // State
    messages,
    isTyping,
    isLoading,
    sessionId,
    isReturningUser,
    checkingExistingSession,
    progress,  // Real-time progress from backend SSE

    // Actions
    sendMessage,
    uploadFile,
    initializeConversation,

    // Session management
    validateCurrentSession,
    handleInteractionError
  };
};