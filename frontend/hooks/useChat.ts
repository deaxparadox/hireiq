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
  timestamp: Date;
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

  // NEW: Get authentication context
  const { session } = useAuth();

  // Save messages and artifacts to sessionStorage (separate to avoid size limits)
  useEffect(() => {
    if (messages.length > 0) {
      // Store messages without artifacts (lightweight)
      const lightMessages = messages.map(m => ({...m, artifact: undefined}));
      
      // Store artifacts separately with message ID reference
      const artifacts = messages
        .filter(m => m.artifact)
        .map(m => ({
          messageId: m.id,
          artifact: m.artifact
        }));
      
      sessionStorage.setItem('chat_messages', JSON.stringify(lightMessages));
      sessionStorage.setItem('chat_artifacts', JSON.stringify(artifacts));
      
      console.log('💾 Saved to sessionStorage:', lightMessages.length, 'messages,', artifacts.length, 'artifacts');
    }
  }, [messages]);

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

  // Load messages and artifacts from sessionStorage
  const loadMessagesFromStorage = (): Message[] => {
    try {
      const savedMessages = sessionStorage.getItem('chat_messages');
      const savedArtifacts = sessionStorage.getItem('chat_artifacts');
      
      if (savedMessages && savedArtifacts) {
        const messages = JSON.parse(savedMessages);
        const artifacts = JSON.parse(savedArtifacts);
        
        // Rejoin artifacts with messages
        const restoredMessages = messages.map((message: any) => {
          const artifactData = artifacts.find((a: any) => a.messageId === message.id);
          if (artifactData) {
            return {...message, artifact: artifactData.artifact};
          }
          return message;
        });
        
        console.log('💾 Restored from sessionStorage:', restoredMessages.length, 'messages with', artifacts.length, 'artifacts');
        return restoredMessages;
      }
    } catch (error) {
      console.error('Error loading from sessionStorage:', error);
    }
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
      
      let greeting = data.message;
      if (!data.is_returning) {
        greeting = "Hi! I'm your Career Discovery Assistant 🚀 I help professionals find amazing companies that match their skills, interests, and ambitions. Tell me about your experience or what kind of opportunities you're exploring!";
      }
      
      setMessages([{
        id: 1,
        type: 'bot',
        content: greeting
      }]);
      
      // Try to restore additional messages from sessionStorage (but preserve session initialization)
      const restoredMessages = loadMessagesFromStorage();
      if (restoredMessages.length > 1) { // More than just greeting
        console.log('🔄 Restoring additional messages from sessionStorage');
        setMessages(restoredMessages);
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
      
      setMessages([{
        id: 1,
        type: 'bot',
        content: "Hi! I'm your Career Discovery Assistant 🚀 I help professionals find amazing companies that match their skills, interests, and ambitions. Tell me about your experience or what kind of opportunities you're exploring!"
      }]);
      
      // Try to restore additional messages from sessionStorage (error case)
      const restoredMessages = loadMessagesFromStorage();
      if (restoredMessages.length > 1) {
        console.log('🔄 Restoring messages from sessionStorage (error case)');
        setMessages(restoredMessages);
      }
      
      const newSessionId = Math.random().toString(36).substring(2) + Date.now().toString(36);
      setSessionId(newSessionId);
    } finally {
      setIsLoading(false);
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
    initializeConversation
  };
};