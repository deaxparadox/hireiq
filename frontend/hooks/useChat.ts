import { useState, useEffect, useRef } from 'react';
import { useAuth } from './useAuth';

interface Message {
  id: number;
  type: 'user' | 'bot';
  content: string;
  panel_data?: PanelData;
}

interface Profile {
  [key: string]: any;
}

// Company interface with all fields
interface Company {
  id?: string;
  name: string;
  industry: string;
  location?: string;
  company_type?: string;
  size?: string;
  description?: string;
  website?: string;
  employee_count?: string;
  founded?: number;
  match_reasons?: string[];
  relevance_score?: number;
  source?: string;
}

// Panel data interface
interface PanelData {
  action: 'show_companies';
  companies: Company[];
  inline_display_count?: number;
  isNewSearch?: boolean;
  totalShown?: number;
}

// Progress event from backend SSE
interface ProgressEvent {
  type: 'progress' | 'complete' | 'ping';
  node?: string;
  display_name?: string;
  step_index?: number;
  total_steps?: number;
  timestamp?: string;
}

interface ChatState {
  messages: Message[];
  isTyping: boolean;
  isLoading: boolean;
  profile: Profile;
  sessionId: string | null;
  isReturningUser: boolean;
  progress: ProgressEvent | null;
}

// EventSource reference for SSE cleanup
let progressEventSource: EventSource | null = null;

export const useChat = () => {
  // Core state
  const [messages, setMessages] = useState<Message[]>([]);
  const [isTyping, setIsTyping] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [profile, setProfile] = useState<Profile>({});
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isReturningUser, setIsReturningUser] = useState(false);
  const [checkingExistingSession, setCheckingExistingSession] = useState(false);

  // Real-time progress from backend SSE
  const [progress, setProgress] = useState<ProgressEvent | null>(null);

  // Use a ref to track next message ID (persists across renders and filtering)
  const nextMessageId = useRef(1);

  // Track if we're in initial load vs active conversation
  const [hasInitialized, setHasInitialized] = useState(false);

  // Get authentication context
  const { session } = useAuth();

  // Save messages to sessionStorage (simplified - no artifacts/panel)
  useEffect(() => {
    if (messages.length > 0) {
      const sessionState = {
        messages: messages,
        sessionId: sessionId,
        lastActivity: new Date().toISOString()
      };

      sessionStorage.setItem('chat_session_state', JSON.stringify(sessionState));

      console.log('💾 Saved session state:', {
        messages: messages.length,
        sessionId: sessionId
      });
    }
  }, [messages, sessionId]);

  // PRESERVED: Your initialization logic
  useEffect(() => {
    if (typeof window !== 'undefined' && localStorage.getItem('career_advisor_session')) {
      setCheckingExistingSession(true);
    }
    initializeConversation();
  }, []);

  useEffect(() => {
    if (sessionId && typeof window !== 'undefined') {
      localStorage.setItem('career_advisor_session', sessionId);
    }
  }, [sessionId]);

  // NEW: Helper function to get auth headers
  const getAuthHeaders = () => {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };

    if (session?.access_token) {
      headers['Authorization'] = `Bearer ${session.access_token}`;
    }

    return headers;
  };

  // NEW: Session validation function
  const validateCurrentSession = async (threadId: string): Promise<boolean> => {
    try {
      console.log('🔍 Validating session:', threadId);
      
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/session/validate`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ thread_id: threadId })
      });

      if (!response.ok) {
        console.warn('Session validation request failed:', response.status);
        return false;
      }

      const result = await response.json();
      console.log('🔍 Session validation result:', result);
      
      return result.valid === true;
    } catch (error) {
      console.warn('Session validation failed:', error);
      return false;
    }
  };

  // NEW: Handle user interaction errors with session recovery
  const handleInteractionError = async (error: any): Promise<boolean> => {
    console.log('🔧 Handling interaction error:', error);
    
    // Check if it's a session validation error
    if (error.status === 422 && error.detail?.error === 'session_invalid') {
      console.log('🔄 Session invalid, attempting recovery...');
      
      if (error.detail?.requires_refresh) {
        // Session expired, need to refresh
        console.log('🔄 Session expired, refreshing conversation...');
        
        // Clear session storage and reinitialize
        sessionStorage.removeItem('chat_session_state');
        localStorage.removeItem('career_advisor_session');
        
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
    console.log('💾 Loading session from storage...');

    // Check if this is an explicit new chat request
    const forceNewChat = sessionStorage.getItem('force_new_chat');
    if (forceNewChat === 'true') {
      console.log('🔄 Force new chat flag detected - skipping session restoration');
      sessionStorage.removeItem('force_new_chat'); // Clear the flag
      return [];
    }

    try {
      const savedState = sessionStorage.getItem('chat_session_state');

      if (savedState) {
        const sessionState = JSON.parse(savedState);

        console.log('💾 Session state found:', {
          messages: sessionState.messages?.length || 0,
          sessionId: sessionState.sessionId
        });

        // Check if session is recent (within last 30 minutes)
        const lastActivity = new Date(sessionState.lastActivity);
        const now = new Date();
        const timeDiff = now.getTime() - lastActivity.getTime();
        const isRecentSession = timeDiff < 30 * 60 * 1000; // 30 minutes

        // Only restore if session is recent
        if (isRecentSession) {
          console.log('💾 Restoring recent session:', sessionState.messages?.length || 0, 'messages');

          // 🐛 FIX: Remove panel_data from restored messages to prevent showing stale companies
          const messagesWithoutPanelData = (sessionState.messages || []).map((msg: Message) => {
            if (msg.panel_data) {
              console.log('🗑️ Removing stale panel_data from cached message:', msg.id);
              const { panel_data, ...messageWithoutPanel } = msg;
              return messageWithoutPanel;
            }
            return msg;
          });

          return messagesWithoutPanelData;
        } else {
          console.log('💾 Session too old, skipping restoration');
        }
      }
    } catch (error) {
      console.error('💾 Error loading session state:', error);
    }

    console.log('💾 No session state found, returning empty');
    return [];
  };

  // PRESERVED: Your helper functions
  const filterProfile = (rawProfile: any) => {
    const filteredProfile: Profile = {};
    const excludeFields = ['extraction_metadata', 'skills_categorized'];
    
    for (const [key, value] of Object.entries(rawProfile)) {
      if (excludeFields.includes(key)) continue;
      if (value === null || value === undefined || value === '') continue;
      if (typeof value === 'object' && !Array.isArray(value)) continue;
      filteredProfile[key] = value;
    }
    
    return filteredProfile;
  };

  // PRESERVED: Your complete initializeConversation function
  const initializeConversation = async () => {
    try {
      console.log('Initializing conversation...');
      
      let existingSessionId = null;
      if (typeof window !== 'undefined') {
        existingSessionId = localStorage.getItem('career_advisor_session');
      }
      console.log('Existing session from localStorage:', existingSessionId);
      
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/chat/initialize`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          session_id: existingSessionId
        })
      });

      if (!response.ok) {
        throw new Error('Failed to initialize conversation');
      }

      const data = await response.json();
      console.log('Initialization response:', data);
      
      setIsReturningUser(data.is_returning);

      // Use the greeting from backend - it always has the latest welcome message
      const greeting = data.message;

      setMessages([{
        id: nextMessageId.current++,
        type: 'bot',
        content: greeting
      }]);

      // Try to restore session state from sessionStorage (inline display - no panel/artifact restoration)
      const restoredMessages = loadSessionFromStorage();

      if (restoredMessages.length > 1) { // More than just greeting
        console.log('💾 Restoring session state with', restoredMessages.length, 'messages');
        setMessages(restoredMessages);

        // Sync nextMessageId to avoid ID conflicts with restored messages
        const maxId = Math.max(...restoredMessages.map(m => m.id));
        nextMessageId.current = maxId + 1;
        console.log('🔄 Synced nextMessageId to', nextMessageId.current, 'after restoring messages');
      }

      setSessionId(data.session_id);

      if (data.profile && Object.keys(data.profile).length > 0) {
        setProfile(filterProfile(data.profile));
      }

      if (data.is_returning && data.last_interaction) {
        console.log('Returning user, last seen:', data.last_interaction);
      }

    } catch (error) {
      console.error('Error initializing conversation:', error);
      if (typeof window !== 'undefined') {
        localStorage.removeItem('career_advisor_session');
      }

      // Use the new welcome message even in error case
      setMessages([{
        id: nextMessageId.current++,
        type: 'bot',
        content: "Hey there! I'm Akira\n\nI find companies in the Netherlands where you can actually get hired - visa sponsorship, culture fit, the works. Save them, and I'll show you matching jobs and who to contact.\n\nWhat industry are you interested in?"
      }]);

      // Try to restore session state from sessionStorage (error case)
      const restoredMessages = loadSessionFromStorage();
      if (restoredMessages.length > 1) {
        console.log('💾 Restoring session state (error case) with', restoredMessages.length, 'messages');
        setMessages(restoredMessages);

        // Sync nextMessageId to avoid ID conflicts with restored messages
        const maxId = Math.max(...restoredMessages.map(m => m.id));
        nextMessageId.current = maxId + 1;
        console.log('🔄 Synced nextMessageId to', nextMessageId.current, 'after restoring messages (error case)');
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
    if (progressEventSource) {
      progressEventSource.close();
      progressEventSource = null;
    }

    // Reset progress state
    setProgress(null);

    try {
      const sseUrl = `${process.env.NEXT_PUBLIC_API_URL}/chat/progress/${currentSessionId}`;
      console.log('📡 Connecting to SSE progress stream:', sseUrl);

      progressEventSource = new EventSource(sseUrl);

      progressEventSource.onmessage = (event) => {
        try {
          const progressData: ProgressEvent = JSON.parse(event.data);
          console.log('📡 Progress event:', progressData);

          if (progressData.type === 'progress') {
            setProgress(progressData);
          } else if (progressData.type === 'complete') {
            console.log('📡 Progress stream complete');
            setProgress(null);
            if (progressEventSource) {
              progressEventSource.close();
              progressEventSource = null;
            }
          }
          // Ignore 'ping' events - they're just keepalives
        } catch (err) {
          console.error('📡 Error parsing progress event:', err);
        }
      };

      progressEventSource.onerror = (error) => {
        console.log('📡 SSE connection closed or error:', error);
        if (progressEventSource) {
          progressEventSource.close();
          progressEventSource = null;
        }
      };

    } catch (err) {
      console.error('📡 Failed to connect to progress stream:', err);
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
      console.log('Sending message with session_id:', sessionId);
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/chat`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          content: userMessage.content,
          session_id: sessionId,
          timestamp: new Date().toISOString()
        }),
      });

      if (!response.ok) {
        const errorData = await response.text();
        throw new Error(`Failed to send message: ${response.status} - ${errorData}`);
      }

      const data = await response.json();
      console.log('Response from backend:', data);

      // Create bot message with panel_data for inline display
      let botMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: data.message,
        panel_data: data.panel_data // Attach panel_data directly to message
      };

      // Log if companies are included for inline display
      if (data.panel_data && data.panel_data.action === 'show_companies') {
        console.log('📊 Companies will display inline:', {
          count: data.panel_data.companies.length,
          inlineCount: data.panel_data.inline_display_count,
          isNewSearch: data.panel_data.isNewSearch
        });
      }

      // Add new message to conversation (keep all previous messages including company cards)
      setMessages(prev => [...prev, botMessage]);
      
      if (data.extracted_fields && Object.keys(data.extracted_fields).length > 0) {
        console.log('Silently extracted:', data.extracted_fields);
        const filteredExtracted = filterProfile(data.extracted_fields);
        setProfile(prev => ({ ...prev, ...filteredExtracted }));
      }
      
    } catch (error) {
      console.error('Error sending message:', error);
      const errorMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: `Sorry, I'm having trouble connecting to the server. Error: ${error instanceof Error ? error.message : 'Unknown error'}`
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsTyping(false);
      // Clean up SSE connection (it should have closed itself, but ensure cleanup)
      setProgress(null);
      if (progressEventSource) {
        progressEventSource.close();
        progressEventSource = null;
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
      console.log('Uploading file:', file.name);
      
      // Add user message indicating file upload
      const userMessage: Message = {
        id: nextMessageId.current++,
        type: 'user',
        content: `📎 Uploaded: ${file.name}`
      };
      setMessages(prev => [...prev, userMessage]);

      // Create headers for file upload (FormData handles Content-Type)
      const headers: Record<string, string> = {};
      if (session?.access_token) {
        headers['Authorization'] = `Bearer ${session.access_token}`;
      }

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/chat/upload`, {
        method: 'POST',
        headers,
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Failed to upload file');
      }

      const data = await response.json();
      console.log('File upload response:', data);

      const botMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: data.message
      };

      setMessages(prev => [...prev, botMessage]);
      
      if (data.extracted_fields) {
        const filteredExtracted = filterProfile(data.extracted_fields);
        setProfile(prev => ({ ...prev, ...filteredExtracted }));
      }

    } catch (error) {
      console.error('Error uploading file:', error);
      const errorMessage: Message = {
        id: nextMessageId.current++,
        type: 'bot',
        content: `Sorry, I couldn't process your file. Error: ${error instanceof Error ? error.message : 'Unknown error'}`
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
    profile,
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