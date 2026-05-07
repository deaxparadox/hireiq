import { useState, useEffect, useRef } from 'react';
import { debugLog, debugError, debugWarn } from '../lib/debugLog';
import { trackEvent } from '@/lib/analytics';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import { useAuth } from './useAuth';
import type {
  Message,
  PanelData,
  ProfileData,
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
          // Sanitize content — old sessions may have stored Gemini content objects
          // {type, text, extras} instead of plain strings (fixed in backend 8bedacb).
          const safeContent = typeof msg.content === 'string'
            ? msg.content
            : Array.isArray(msg.content)
              ? (msg.content as unknown[]).map((p) =>
                  typeof p === 'string' ? p :
                  (p && typeof p === 'object' && 'text' in p) ? String((p as Record<string, unknown>).text) : ''
                ).join('')
              : (msg.content && typeof msg.content === 'object' && 'text' in (msg.content as object))
                ? String((msg.content as Record<string, unknown>).text)
                : String(msg.content ?? '');

          if (msg.panel_data) {
            const { panel_data, ...messageWithoutPanel } = msg;
            return { ...messageWithoutPanel, content: safeContent };
          }
          return { ...msg, content: safeContent };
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

  // Core state
  const [messages, setMessages] = useState<Message[]>(initialBootstrap.messages);
  const [isTyping, setIsTyping] = useState(false);
  const [isLoading, setIsLoading] = useState(!initialBootstrap.hasStoredState);
  const [sessionId, setSessionId] = useState<string | null>(initialBootstrap.sessionId);
  // TypingIndicator always uses its FALLBACK_STEPS animation (SSE endpoint removed)
  const progress = null;

  // Use a ref to track next message ID (persists across renders and filtering)
  const nextMessageId = useRef(initialBootstrap.nextMessageId);
  const activeRequestsRef = useRef<Set<AbortController>>(new Set());
  const mountedRef = useRef(true);

  // Track if we're in initial load vs active conversation
  const [hasInitialized, setHasInitialized] = useState(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      activeRequestsRef.current.forEach((controller) => controller.abort());
      activeRequestsRef.current.clear();
    };
  }, []);

  const createTrackedRequest = (): AbortController => {
    const controller = new AbortController();
    activeRequestsRef.current.add(controller);
    return controller;
  };

  const finishTrackedRequest = (controller: AbortController) => {
    activeRequestsRef.current.delete(controller);
  };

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

  // Wait for auth to resolve before initializing conversation
  const hasInitializedRef = useRef(false);
  useEffect(() => {
    if (authLoading || hasInitializedRef.current) return;
    hasInitializedRef.current = true;

    initializeConversation();
  }, [authLoading]);

  useEffect(() => {
    if (sessionId && typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEYS.sessionId, sessionId);
    }
  }, [sessionId]);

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

  const initializeConversation = () => {
    const restoredMessages = loadSessionFromStorage();

    if (restoredMessages.length > 1) {
      setMessages(restoredMessages);
      nextMessageId.current = Math.max(...restoredMessages.map(m => m.id)) + 1;
    } else {
      setMessages([{
        id: nextMessageId.current++,
        type: 'bot',
        content: "Hey there! I'm Akira\n\nI find companies in the Netherlands where you can actually get hired - visa sponsorship, culture fit, the works. Save them, and I'll show you matching jobs and who to contact.\n\nWhat industry are you interested in?"
      }]);
    }

    const storedSessionId = typeof window !== 'undefined'
      ? localStorage.getItem(STORAGE_KEYS.sessionId)
      : null;
    const newSessionId = storedSessionId
      || (Math.random().toString(36).substring(2) + Date.now().toString(36));

    setSessionId(newSessionId);
    setIsLoading(false);
    setHasInitialized(true);
  };

  // MODIFIED: Your sendMessage function with panel_data detection
  const sendMessage = async (content: string) => {
    if (!content.trim() || !sessionId) return;

    const userMessage: Message = {
      id: nextMessageId.current++,
      type: 'user',
      content: content
    };

    setMessages(prev => [...prev, userMessage]);
    setIsTyping(true);
    const controller = createTrackedRequest();

    try {
      debugLog('Sending message');
      const data = await apiClient<{
        message: string;
        panel_data?: PanelData;
        extracted_fields?: Record<string, unknown>;
      }>('/chat', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({
          message: userMessage.content,
          thread_id: sessionId,
        }),
      });
      if (!mountedRef.current || controller.signal.aborted) return;
      debugLog('Response from backend');

      // Ensure message content is always a plain string — Gemini may return
      // content as a list of parts [{type, text, extras}] on non-tool responses.
      const safeMessage = typeof data.message === 'string'
        ? data.message
        : Array.isArray(data.message)
          ? (data.message as unknown[]).map((p) =>
              typeof p === 'string' ? p :
              (p && typeof p === 'object' && 'text' in p) ? String((p as Record<string, unknown>).text) : ''
            ).join('')
          : String(data.message ?? '');

      // Create bot message with panel_data for inline display
      let botMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: safeMessage,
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
      if (isApiAbortError(error)) return;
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
      finishTrackedRequest(controller);
      if (mountedRef.current) {
        setIsTyping(activeRequestsRef.current.size > 0);
      }
    }
  };

  // NEW: File upload function for CV/resume
  const uploadFile = async (file: File) => {
    if (!sessionId) return;

    const formData = new FormData();
    formData.append('file', file);
    formData.append('session_id', sessionId);
    const controller = createTrackedRequest();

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
        signal: controller.signal,
        body: formData,
      });
      if (!mountedRef.current || controller.signal.aborted) return;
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
      if (isApiAbortError(error)) return;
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
      finishTrackedRequest(controller);
      if (mountedRef.current) {
        setIsTyping(activeRequestsRef.current.size > 0);
      }
    }
  };

  return {
    // State
    messages,
    isTyping,
    isLoading,
    sessionId,
    progress,

    // Actions
    sendMessage,
    uploadFile,
    initializeConversation,
  };
};