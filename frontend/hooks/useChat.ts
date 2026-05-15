import { useState, useEffect, useRef } from 'react';
import { debugLog, debugError, debugWarn } from '../lib/debugLog';
import { trackEvent } from '@/lib/analytics';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import { streamChat, ChatStreamError, isAbortError as isSseAbortError } from '@/lib/sseChat';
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

          // Preserve panel_data so inline company cards survive a sidebar
          // navigation round trip (Explore → Pipeline → Explore). Previously
          // panel_data was stripped here, which left an empty bubble next
          // to a "10 companies returned" message after restore.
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
  // Mirror sessionId in a ref so sync code (sendMessage / uploadFile) can
  // read the latest value even within the same render that just queued a
  // setSessionId — avoids a race where the user fires off a message before
  // React has flushed the post-init state update.
  const sessionIdRef = useRef<string | null>(initialBootstrap.sessionId);
  useEffect(() => {
    sessionIdRef.current = sessionId;
  }, [sessionId]);

  // Synchronously resolve a usable session id. If the state value is still
  // null (initialize hasn't flushed yet), generate one inline, update the
  // ref + state, and return it so the call can proceed without dropping.
  const ensureSessionId = (): string => {
    if (sessionIdRef.current) return sessionIdRef.current;
    const stored = typeof window !== 'undefined'
      ? localStorage.getItem(STORAGE_KEYS.sessionId)
      : null;
    const fresh = stored
      || (Math.random().toString(36).substring(2) + Date.now().toString(36));
    sessionIdRef.current = fresh;
    setSessionId(fresh);
    return fresh;
  };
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
    if (!content.trim()) return;
    const activeSessionId = ensureSessionId();

    const userMessage: Message = {
      id: nextMessageId.current++,
      type: 'user',
      content: content
    };

    setMessages(prev => [...prev, userMessage]);
    setIsTyping(true);
    const controller = createTrackedRequest();

    // SSE-streamed chat. We pre-allocate an empty bot message and append
    // chunks as they arrive so the user sees text materialize in real time.
    // Once the `done` event lands we stamp the final panel_data on the same
    // message and stop the typing indicator.
    const botMessageId = nextMessageId.current++;
    let botMessageAdded = false;
    let accumulatedText = '';
    let panelData: PanelData | undefined = undefined;
    let pendingPanelData: PanelData | undefined = undefined;
    let companiesShown = false;
    let streamErrorMessage: string | null = null;

    const ensureBotMessage = () => {
      if (botMessageAdded) return;
      botMessageAdded = true;
      setMessages(prev => [
        ...prev,
        { id: botMessageId, type: 'bot', content: '' },
      ]);
    };

    const updateBotMessage = (next: { content?: string; panel_data?: PanelData }) => {
      setMessages(prev =>
        prev.map(m => (m.id === botMessageId ? { ...m, ...next } : m)),
      );
    };

    // Typewriter buffer: Gemini often delivers tokens in big bursts (whole
    // sentences in one chunk), which makes the UI flip from empty → full
    // sentence rather than feel like typing. We accept chunks into `target`
    // (ground truth) and progressively reveal them via `displayed` on a
    // 16ms RAF-style tick. Reveal speed scales with backlog so we never
    // fall further behind, and flushes immediately when the stream ends.
    let target = '';
    let displayed = '';
    let typewriterTimer: ReturnType<typeof setInterval> | null = null;
    const stopTypewriter = () => {
      if (typewriterTimer) {
        clearInterval(typewriterTimer);
        typewriterTimer = null;
      }
    };
    const startTypewriter = () => {
      if (typewriterTimer) return;
      typewriterTimer = setInterval(() => {
        if (displayed.length >= target.length) {
          stopTypewriter();
          return;
        }
        const backlog = target.length - displayed.length;
        // Reveal more characters when backlog is large so we catch up to
        // a fast LLM, fewer when backlog is small so it feels typed.
        const advance = Math.max(2, Math.ceil(backlog / 8));
        displayed = target.slice(0, displayed.length + advance);
        updateBotMessage({ content: displayed });
      }, 16);
    };
    const flushTypewriter = () => {
      stopTypewriter();
      if (displayed !== target) {
        displayed = target;
        updateBotMessage({ content: displayed });
      }
    };
    const resetTypewriter = () => {
      stopTypewriter();
      target = '';
      displayed = '';
    };

    try {
      debugLog('Streaming message via /chat/stream');
      ensureBotMessage();

      for await (const event of streamChat({
        message: userMessage.content,
        thread_id: activeSessionId,
        signal: controller.signal,
      })) {
        if (!mountedRef.current || controller.signal.aborted) return;

        switch (event.type) {
          case 'thread_id':
            // Server may have minted a new thread_id; we don't reassign
            // sessionId here because the existing session storage flow
            // handles continuity. The first chat after sign-in uses the
            // anonymous session id and the server creates the thread.
            break;
          case 'text':
            accumulatedText += event.chunk;
            target = accumulatedText;
            startTypewriter();
            if (pendingPanelData !== undefined) {
              displayed = target;
              updateBotMessage({ content: displayed, panel_data: pendingPanelData });
              pendingPanelData = undefined;
            }
            break;
          case 'text_reset':
            // A tool call materialized after some text streamed (rare with
            // Gemini but possible). Discard the buffered text so the tool
            // result lands on a clean slate.
            accumulatedText = '';
            resetTypewriter();
            updateBotMessage({ content: '' });
            break;
          case 'panel_data': {
            const data = event.data as PanelData | undefined;
            panelData = data;
            pendingPanelData = data;
            if (data?.action === 'show_companies' && data.companies?.length && !companiesShown) {
              companiesShown = true;
              trackEvent('companies_viewed', { companies_count: data.companies.length });
            }
            break;
          }
          case 'done':
            // Server's accumulated text wins over our local concat in case
            // of any drift; panel_data is also re-stamped from the final.
            if (event.response) {
              accumulatedText = event.response;
              target = accumulatedText;
            }
            if (event.panel_data) {
              panelData = event.panel_data as PanelData;
            }
            // Flush remaining typewriter backlog so the user sees the full
            // response immediately on done, then stamp panel_data.
            flushTypewriter();
            updateBotMessage({ content: accumulatedText, panel_data: panelData });
            break;
          case 'error':
            streamErrorMessage = event.message;
            break;
        }
      }

      if (streamErrorMessage) {
        // Backend signaled an error mid-stream. Replace the bot bubble with
        // the error text rather than leaving a half-streamed message.
        stopTypewriter();
        updateBotMessage({ content: streamErrorMessage, panel_data: undefined });
      } else if (
        botMessageAdded &&
        !accumulatedText.trim() &&
        !(panelData?.companies?.length)
      ) {
        // Stream finished cleanly but produced nothing useful (no text, no
        // companies). Surface a fallback so the user isn't staring at a blank
        // chat after sending a message.
        updateBotMessage({
          content: "I couldn't find anything to show for that. Try rephrasing or being more specific.",
          panel_data: undefined,
        });
      }

      trackEvent('chat_message_sent', { message_length: content.trim().length });
    } catch (error) {
      if (isApiAbortError(error) || isSseAbortError(error)) {
        stopTypewriter();
        return;
      }
      debugError('Error streaming message:', error);
      const isStream429 = error instanceof ChatStreamError && error.status === 429;
      const retryAfter = isStream429 ? error.retryAfter : undefined;
      const fallback = isStream429
        ? `You're sending messages too quickly. Please wait ${retryAfter ?? 60} seconds and try again.`
        : `Sorry, I'm having trouble connecting to the server. Error: ${error instanceof Error ? error.message : 'Unknown error'}`;

      stopTypewriter();
      if (botMessageAdded) {
        updateBotMessage({ content: fallback, panel_data: undefined });
      } else {
        setMessages(prev => [...prev, { id: botMessageId, type: 'bot', content: fallback }]);
      }
    } finally {
      stopTypewriter();
      finishTrackedRequest(controller);
      if (mountedRef.current) {
        setIsTyping(activeRequestsRef.current.size > 0);
      }
    }
  };

  // NEW: File upload function for CV/resume
  const uploadFile = async (file: File) => {
    const activeSessionId = ensureSessionId();

    const formData = new FormData();
    formData.append('file', file);
    formData.append('session_id', activeSessionId);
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