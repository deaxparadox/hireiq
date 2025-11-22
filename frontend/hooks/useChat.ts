import { useState, useEffect } from 'react';
import { useAuth } from './useAuth';

interface Message {
  id: number;
  type: 'user' | 'bot';
  content: string;
  artifact?: Artifact;
}

interface Artifact {
  type: 'company_results';
  companies: Company[];
  searchQuery?: string;
  timestamp: Date | string;
  created_by_intent: string;
}

interface Profile {
  [key: string]: any;
}

// NEW: Company interface
interface Company {
  name: string;
  industry: string;
  location?: string;
  company_type?: string;
  description?: string;
  website?: string;
  employee_count?: string;
}

// NEW: Panel data interface
interface PanelData {
  action: 'show_companies';
  companies: Company[];
  isNewSearch?: boolean;
  totalShown?: number;
  previouslyShown?: Company[];
}

interface ChatState {
  messages: Message[];
  isTyping: boolean;
  isLoading: boolean;
  profile: Profile;
  sessionId: string | null;
  isReturningUser: boolean;
  // NEW: Panel state
  isPanelOpen: boolean;
  panelCompanies: Company[];
  isNewSearch: boolean;
}

export const useChat = () => {
  // PRESERVED: All your existing state
  const [messages, setMessages] = useState<Message[]>([]);
  const [isTyping, setIsTyping] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [profile, setProfile] = useState<Profile>({});
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isReturningUser, setIsReturningUser] = useState(false);
  const [checkingExistingSession, setCheckingExistingSession] = useState(false);

  // NEW: Panel state
  const [isPanelOpen, setIsPanelOpen] = useState(false);
  const [panelCompanies, setPanelCompanies] = useState<Company[]>([]);
  const [isNewSearch, setIsNewSearch] = useState(true);

  // NEW: Track if we're in initial load vs active conversation
  const [hasInitialized, setHasInitialized] = useState(false);

  // NEW: Get authentication context
  const { session } = useAuth();

  // Save messages and session state to sessionStorage
  useEffect(() => {
    if (messages.length > 0) {
      // Store messages with preserved artifact data for proper restoration
      const messagesWithMetadata = messages.map(m => ({
        ...m,
        // Keep essential artifact data for restoration, but optimize storage
        artifact: m.artifact ? {
          type: m.artifact.type,
          companies: m.artifact.companies, // CRITICAL: Keep the actual companies for this artifact
          searchQuery: m.artifact.searchQuery,
          timestamp: m.artifact.timestamp,
          created_by_intent: m.artifact.created_by_intent
        } : undefined,
        // Store metadata about whether this message should have an artifact
        hadArtifact: !!m.artifact,
        artifactIntent: m.artifact?.created_by_intent
      }));
      
      // Get existing session state to preserve artifact restoration data
      let existingState = null;
      try {
        const saved = sessionStorage.getItem('chat_session_state');
        if (saved) {
          existingState = JSON.parse(saved);
        }
      } catch (error) {
        console.warn('Failed to parse existing session state:', error);
      }
      
      // Determine if we ever had search results (for artifact restoration)
      const hasArtifactMessages = messagesWithMetadata.some(m => m.hadArtifact);
      const currentlyHasSearch = isPanelOpen && panelCompanies.length > 0;
      const previouslyHadSearch = existingState?.hasActiveSearch || false;
      
      // Preserve search state if we have artifacts, even if panel is currently hidden
      const preservedSearchState = hasArtifactMessages || currentlyHasSearch || previouslyHadSearch;
      
      // Preserve company data for artifact restoration if we have artifacts
      const preservedCompanies = hasArtifactMessages && panelCompanies.length === 0 
        ? (existingState?.panelCompanies || [])  // Keep previous companies for restoration
        : panelCompanies;  // Use current companies
      
      // Store current session state for restoration
      const sessionState = {
        messages: messagesWithMetadata,
        panelOpen: isPanelOpen,
        panelCompanies: preservedCompanies,  // Preserve for artifact restoration
        isNewSearch: isNewSearch,
        sessionId: sessionId,
        lastActivity: new Date().toISOString(),
        // Preserve search state if we have artifacts that need restoration
        hasActiveSearch: preservedSearchState && (preservedCompanies.length > 0 || hasArtifactMessages)
      };
      
      sessionStorage.setItem('chat_session_state', JSON.stringify(sessionState));
      
      console.log('💾 Saved session state (selective):', {
        messages: messagesWithMetadata.length,
        messagesWithArtifacts: messagesWithMetadata.filter(m => m.hadArtifact).length,
        panelOpen: isPanelOpen,
        currentCompanies: panelCompanies.length,
        preservedCompanies: preservedCompanies.length,
        hasActiveSearch: sessionState.hasActiveSearch,
        preservedSearchState
      });
    }
  }, [messages, isPanelOpen, panelCompanies, isNewSearch, sessionId]);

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
          id: messages.length + 1,
          type: 'bot',
          content: '🔄 Session expired. I\'ve refreshed our conversation. Please try your action again.'
        };
        setMessages(prev => [...prev, errorMessage]);
        
        return true; // Indicates recovery attempted
      }
    }
    
    return false; // No recovery possible
  };

  // Load session state from sessionStorage with smart restoration
  const loadSessionFromStorage = (): { messages: Message[], shouldRestorePanel: boolean, panelData?: any } => {
    console.log('🔍 DEBUG: Loading session from storage...');
    
    try {
      const savedState = sessionStorage.getItem('chat_session_state');
      
      console.log('🔍 DEBUG: Raw saved state:', savedState ? 'Found' : 'Not found');
      
      if (savedState) {
        const sessionState = JSON.parse(savedState);
        
        console.log('🔍 DEBUG: Parsed session state:', {
          messages: sessionState.messages?.length || 0,
          messagesWithArtifacts: sessionState.messages?.filter((m: any) => m.hadArtifact)?.length || 0,
          panelOpen: sessionState.panelOpen,
          panelCompanies: sessionState.panelCompanies?.length || 0,
          hasActiveSearch: sessionState.hasActiveSearch,
          sessionId: sessionState.sessionId
        });
        
        // Check if session is recent (within last 30 minutes for page refresh)
        const lastActivity = new Date(sessionState.lastActivity);
        const now = new Date();
        const timeDiff = now.getTime() - lastActivity.getTime();
        const isRecentSession = timeDiff < 30 * 60 * 1000; // 30 minutes
        
        console.log('💾 Session state found:', {
          messages: sessionState.messages?.length || 0,
          hasActiveSearch: sessionState.hasActiveSearch,
          isRecent: isRecentSession,
          timeSinceLastActivity: Math.round(timeDiff / 1000) + 's'
        });
        
        // Only restore panel if:
        // 1. Session is recent (page refresh, not stale)
        // 2. Had an active search with companies
        // 3. Session ID matches current localStorage session
        const currentSessionId = localStorage.getItem('career_advisor_session');
        const sessionMatches = sessionState.sessionId === currentSessionId;
        
        const shouldRestorePanel = isRecentSession && 
                                 sessionState.hasActiveSearch && 
                                 sessionMatches;
        
        console.log('🔄 Panel restoration decision:', {
          shouldRestore: shouldRestorePanel,
          isRecent: isRecentSession,
          hasActiveSearch: sessionState.hasActiveSearch,
          sessionMatches: sessionMatches,
          currentSessionId,
          storedSessionId: sessionState.sessionId
        });
        
        return {
          messages: sessionState.messages || [],
          shouldRestorePanel,
          panelData: shouldRestorePanel ? {
            companies: sessionState.panelCompanies || [],
            isNewSearch: sessionState.isNewSearch !== undefined ? sessionState.isNewSearch : false
          } : undefined
        };
      }
    } catch (error) {
      console.error('🔍 DEBUG: Error loading session state:', error);
    }
    
    console.log('🔍 DEBUG: No session state found, returning empty');
    return { messages: [], shouldRestorePanel: false };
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
      
      let greeting = data.message;
      if (!data.is_returning) {
        greeting = "Hi! I'm your Career Discovery Assistant 🚀 I help professionals find amazing companies that match their skills, interests, and ambitions. Tell me about your experience or what kind of opportunities you're exploring!";
      }
      
      setMessages([{
        id: 1,
        type: 'bot',
        content: greeting
      }]);
      
      // Try to restore session state from sessionStorage
      console.log('🔄 DEBUG: About to load session from storage...');
      const { messages: restoredMessages, shouldRestorePanel, panelData } = loadSessionFromStorage();
      
      console.log('🔄 DEBUG: Loaded session result:', {
        restoredMessages: restoredMessages.length,
        shouldRestorePanel,
        panelData: panelData ? `${panelData.companies.length} companies` : 'none'
      });
      
      if (restoredMessages.length > 1) { // More than just greeting
        console.log('🔄 Restoring session state with', restoredMessages.length, 'messages');
        setMessages(restoredMessages);

        // Restore panel state ONLY if we haven't initialized yet (initial page load)
        // This prevents old sessionStorage companies from overriding new API responses
        if (shouldRestorePanel && panelData && !hasInitialized) {
          console.log('🔄 Restoring panel state with', panelData.companies.length, 'companies (initial load only)');
          setPanelCompanies(panelData.companies);
          setIsNewSearch(panelData.isNewSearch);
          setIsPanelOpen(true);
          
          // Recreate artifacts for messages that originally had them
          console.log('🎨 DEBUG: Starting artifact recreation...');
          console.log('🎨 DEBUG: Messages to process:', restoredMessages.map((m: any, i) => ({
            index: i,
            type: m.type,
            hadArtifact: m.hadArtifact,
            artifactIntent: m.artifactIntent,
            contentPreview: m.content.substring(0, 30) + '...'
          })));
          
          const messagesWithArtifacts = restoredMessages.map((message: any, index) => {
            // Check if this message has preserved artifact data
            if (message.artifact) {
              console.log('🎨 Restoring preserved artifact for message:', {
                index,
                contentPreview: message.content.substring(0, 50) + '...',
                intent: message.artifact.created_by_intent,
                searchQuery: message.artifact.searchQuery?.substring(0, 30) + '...',
                companiesCount: message.artifact.companies?.length || 0
              });
              
              // Artifact data is already preserved, just clean up metadata
              const restoredMessage = {
                ...message,
                artifact: {
                  ...message.artifact,
                  timestamp: new Date(message.artifact.timestamp) // Ensure proper Date object
                }
              };
              
              // Clean up metadata fields
              delete restoredMessage.hadArtifact;
              delete restoredMessage.artifactIntent;
              
              return restoredMessage;
            }
            
            // For messages that had artifacts but lost data (fallback to panel data)
            else if (message.hadArtifact && message.type === 'bot' && panelData.companies.length > 0) {
              const precedingUserMessage = index > 0 ? restoredMessages[index - 1] : null;
              const userQuery = precedingUserMessage?.content || 'Previous search';
              
              console.log('🔄 Fallback: Recreating artifact with panel data for message:', {
                index,
                contentPreview: message.content.substring(0, 50) + '...',
                intent: message.artifactIntent,
                companiesCount: panelData.companies.length
              });
              
              const recreatedMessage = {
                ...message,
                artifact: {
                  type: 'company_results' as const,
                  companies: panelData.companies,
                  searchQuery: userQuery,
                  timestamp: new Date(),
                  created_by_intent: message.artifactIntent || 'search_companies'
                }
              };
              
              delete recreatedMessage.hadArtifact;
              delete recreatedMessage.artifactIntent;
              
              return recreatedMessage;
            }
            
            // Clean up metadata for messages without artifacts
            const cleanMessage = { ...message };
            delete cleanMessage.hadArtifact;
            delete cleanMessage.artifactIntent;
            
            return cleanMessage;
          });
          
          setMessages(messagesWithArtifacts);
          const artifactCount = messagesWithArtifacts.filter(m => m.artifact).length;
          console.log('🎨 DEBUG: Artifact recreation complete:', {
            totalMessages: messagesWithArtifacts.length,
            messagesWithArtifacts: artifactCount,
            recreatedSuccessfully: artifactCount > 0
          });
        }
      }
      
      // Clean up old storage formats
      sessionStorage.removeItem('chat_artifacts');
      sessionStorage.removeItem('chat_messages');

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
      
      setMessages([{
        id: 1,
        type: 'bot',
        content: "Hi! I'm your Career Discovery Assistant 🚀 I help professionals find amazing companies that match their skills, interests, and ambitions. Tell me about your experience or what kind of opportunities you're exploring!"
      }]);
      
      // Try to restore session state from sessionStorage (error case)
      const { messages: restoredMessages, shouldRestorePanel, panelData } = loadSessionFromStorage();
      if (restoredMessages.length > 1) {
        console.log('🔄 Restoring session state (error case) with', restoredMessages.length, 'messages');
        setMessages(restoredMessages);

        // Restore panel state even in error case if appropriate (only on initial load)
        if (shouldRestorePanel && panelData && !hasInitialized) {
          console.log('🔄 Restoring panel state (error case) with', panelData.companies.length, 'companies');
          setPanelCompanies(panelData.companies);
          setIsNewSearch(panelData.isNewSearch);
          setIsPanelOpen(true);
        }
      }
      
      // Clean up old storage formats
      sessionStorage.removeItem('chat_artifacts');
      sessionStorage.removeItem('chat_messages');

      const newSessionId = Math.random().toString(36).substring(2) + Date.now().toString(36);
      setSessionId(newSessionId);
    } finally {
      setIsLoading(false);
      // Mark initialization as complete (both success and error cases)
      setHasInitialized(true);
    }
  };

  // MODIFIED: Your sendMessage function with panel_data detection
  const sendMessage = async (content: string) => {
    if (!content.trim() || !sessionId) return;

    const userMessage: Message = {
      id: messages.length + 1,
      type: 'user',
      content: content
    };
    
    setMessages(prev => [...prev, userMessage]);
    setIsTyping(true);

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

      // Create bot message with potential artifact
      let botMessage: Message = {
        id: messages.length + 2,
        type: 'bot',
        content: data.message
      };

      // NEW: Check for panel_data in response and create artifact
      if (data.panel_data && data.panel_data.action === 'show_companies') {
        console.log('🎯 Panel data detected:', data.panel_data);
        
        // Open panel with companies
        setPanelCompanies(data.panel_data.companies);
        setIsNewSearch(data.panel_data.isNewSearch ?? true);
        setIsPanelOpen(true);
        
        // Enhanced intent extraction with multiple fallback sources
        const extractIntent = (data: any): string => {
          const sources = [
            data.intent_metadata?.intent,
            data.raw_extraction?.intent, 
            data.extracted_fields?.intent,
            data.extraction_metadata?.intent,
            data.intent
          ];
          
          const intent = sources.find(source => source && typeof source === 'string') || 'unknown';
          console.log('🎯 Intent extraction debug:', { 
            sources, 
            selectedIntent: intent,
            dataKeys: Object.keys(data)
          });
          return intent;
        };
        
        const intent = extractIntent(data);
        console.log('🎯 Final intent for artifact creation:', intent);
        
        // Create artifact for the message WITH creation intent
        botMessage.artifact = {
          type: 'company_results',
          companies: data.panel_data.companies,
          searchQuery: content, // Use the user's original query
          timestamp: new Date(),
          created_by_intent: intent // Store the intent that created this artifact
        };
        
        // Log panel state
        console.log('📊 Panel opened with', data.panel_data.companies.length, 'companies');
        console.log('🎨 Artifact created for message:', botMessage.artifact);
      } else {
        // Clear panel when no companies should be shown (prevents stale data)
        setIsPanelOpen(false);
        setPanelCompanies([]);
        console.log('🔄 Panel cleared - no panel_data in response');
      }
      
      setMessages(prev => [...prev, botMessage]);
      
      if (data.extracted_fields && Object.keys(data.extracted_fields).length > 0) {
        console.log('Silently extracted:', data.extracted_fields);
        const filteredExtracted = filterProfile(data.extracted_fields);
        setProfile(prev => ({ ...prev, ...filteredExtracted }));
      }
      
    } catch (error) {
      console.error('Error sending message:', error);
      const errorMessage: Message = {
        id: messages.length + 2,
        type: 'bot',
        content: `Sorry, I'm having trouble connecting to the server. Error: ${error.message}`
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsTyping(false);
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
        id: messages.length + 1,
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
        id: messages.length + 2,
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
        id: messages.length + 2,
        type: 'bot',
        content: `Sorry, I couldn't process your file. Error: ${error.message}`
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
    
    // NEW: Panel state
    isPanelOpen,
    setIsPanelOpen,
    panelCompanies,
    isNewSearch,
    
    // Actions
    sendMessage,
    uploadFile,
    initializeConversation,
    
    // NEW: Session management
    validateCurrentSession,
    handleInteractionError
  };
};