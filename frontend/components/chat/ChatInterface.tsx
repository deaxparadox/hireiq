"use client";

import React, { useState, useRef, useEffect } from 'react';
import { useChat } from '../../hooks/useChat';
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
  onPanelData?: (data: { isOpen: boolean; companies?: any[]; isNewSearch?: boolean }) => void;  // NEW: Panel data callback
  isPanelOpen?: boolean;  // NEW: Panel state from parent
  onArtifactClick?: (artifact: any) => void;  // NEW: Artifact click handler
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({ 
  fileUploadTrigger, 
  sidebarCollapsed, 
  onProfileUpdate,
  onSessionIdUpdate,
  onPanelData,  // NEW: Receive panel data callback
  isPanelOpen = false,  // NEW: Receive panel state
  onArtifactClick  // NEW: Receive artifact click handler
}) => {
  const {
    messages,
    isTyping,
    isLoading,
    profile,
    sessionId,
    isReturningUser,
    
    // NEW: Panel state from useChat hook
    isPanelOpen: panelOpen,
    setIsPanelOpen,
    panelCompanies,
    isNewSearch,
    
    sendMessage,
    uploadFile
  } = useChat();

  const [inputValue, setInputValue] = useState('');
  const [hasMessages, setHasMessages] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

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

  // NEW: Pass panel data to parent when it changes
  useEffect(() => {
    if (onPanelData) {
      onPanelData({
        isOpen: panelOpen,
        companies: panelCompanies,
        isNewSearch: isNewSearch
      });
      console.log('🎯 ChatInterface: Panel data sent to parent', {
        isOpen: panelOpen,
        companiesCount: panelCompanies.length
      });
    }
  }, [panelOpen, panelCompanies, isNewSearch, onPanelData]);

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
    
    // Immediately set hasMessages to true for smooth transition
    if (!hasMessages) {
      setHasMessages(true);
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

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center layout-background">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col h-screen relative layout-background">
      
      {/* Removed redundant Hide/Show Companies button - users can use the X in the panel header */}
      
      {/* Chat Messages Area - Only visible when there are messages */}
      {hasMessages && (
        <div className="flex-1 overflow-y-auto chat-messages-container">
          <div className="max-w-4xl mx-auto px-6 py-8">
            <div className="space-y-8">
              {messages.map((message, index) => (
                <MessageBubble
                  key={message.id}
                  message={message}
                  isUser={message.type === 'user'}
                  onArtifactClick={onArtifactClick}
                  onEditMessage={handleEditMessage}
                />
              ))}
              
              {isTyping && (
                <div className="mt-8">
                  <TypingIndicator />
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>
        </div>
      )}

      {/* Perplexity-style Landing Page - Centered heading + input */}
      {!hasMessages && (
        <div className="landing-page-container">
          <div className="landing-content">
            {/* Prominent heading */}
            <div>
              <h1 className="landing-heading">
                InterestInk
              </h1>
              <p className="landing-subtitle">
                Discover companies personalized for you
              </p>
            </div>

            {/* Chat input */}
            <div className="landing-input-container">
              <ChatInput
                value={inputValue}
                onChange={setInputValue}
                onSend={handleSend}
                onKeyPress={handleKeyPress}
                disabled={!sessionId}
                isLarge={true}
                placeholder={
                  sessionId 
                    ? "Who do you want to work with next?" 
                    : "Initializing..."
                }
              />
              
              {/* Centered hint text */}
              <div className="landing-hint">
                💡 Try: "I'm a frontend developer interested in fintech startups" or "Show me companies in Amsterdam"
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Chat Input Positioning - Only for conversation mode */}
      {hasMessages && (
        <div className="absolute bottom-5 left-1/2 transform -translate-x-1/2 z-20 w-full max-w-4xl px-6">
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
                ? "Ask anything or @mention a Space" 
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