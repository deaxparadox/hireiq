"use client";

import React from 'react';
import { SparklesIcon, UserIcon } from '@heroicons/react/24/outline';
import ActionBar from './ActionBar';
import MessageActions from './MessageActions';

interface Message {
  id: number;
  type: 'user' | 'bot';
  content: string;
}

interface MessageBubbleProps {
  message: Message;
  isUser: boolean;
  showDivider?: boolean;
}

const MessageBubble: React.FC<MessageBubbleProps> = ({ message, isUser, showDivider = false }) => {
  return (
    <div className="w-full">
      {/* Divider between user question and bot answer */}
      {showDivider && (
        <div className="w-full h-px my-6 message-divider" />
      )}
      
      <div className="group w-full">
        {/* Message Container - Both user and bot messages are left-aligned */}
        <div className="flex gap-4 w-full">
          {/* Avatar */}
          <div className="flex-shrink-0 mt-1">
            <div 
              className={`
                w-8 h-8 rounded-full flex items-center justify-center
                ${isUser 
                  ? 'message-avatar-user' 
                  : 'border message-avatar-bot'
                }
              `}
            >
              {isUser ? (
                <UserIcon className="w-4 h-4" />
              ) : (
                <SparklesIcon className="w-4 h-4" />
              )}
            </div>
          </div>

          {/* Message Content Area */}
          <div className="flex-1 min-w-0">
            {/* Message Content - No right-side actions */}
            <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text">
              {message.content}
            </div>

            {/* Bottom Actions Row - Share/Export/Rewrite on left, Thumbs/Copy/Menu on right */}
            <div className="flex items-center justify-between mt-3 opacity-0 group-hover:opacity-100 transition-opacity duration-200">
              {/* Left side - Share, Export, Rewrite */}
              <ActionBar
                messageId={message.id}
                messageContent={message.content}
                isUser={isUser}
              />

              {/* Right side - Thumbs, Copy, Menu */}
              <MessageActions
                messageId={message.id}
                messageContent={message.content}
                isUser={isUser}
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default MessageBubble;