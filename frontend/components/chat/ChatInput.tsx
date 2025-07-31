"use client";

import React, { useRef, useEffect } from 'react';
import { ArrowUpIcon } from '@heroicons/react/24/outline';

interface ChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onKeyPress: (e: React.KeyboardEvent) => void;
  disabled?: boolean;
  placeholder?: string;
  isLarge?: boolean;
}

const ChatInput: React.FC<ChatInputProps> = ({
  value,
  onChange,
  onSend,
  onKeyPress,
  disabled = false,
  placeholder = "Type your message...",
  isLarge = false
}) => {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      const maxHeight = isLarge ? 200 : 120;
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, maxHeight) + 'px';
    }
  }, [value, isLarge]);

  return (
    <div className="relative w-full">
      {/* Input Container */}
      <div 
        className={`
          relative flex items-end gap-3 transition-all duration-700 ease-in-out
          ${isLarge 
            ? 'p-4 shadow-2xl border-2 chat-input-container-large' 
            : 'p-3 shadow-lg border chat-input-container-small'
          }
        `}
      >
        {/* Text Input - Fixed alignment */}
        <div className="flex-1 relative">
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyPress={onKeyPress}
            placeholder={placeholder}
            disabled={disabled}
            rows={1}
            className={`
              w-full resize-none bg-transparent chat-input-textarea-aligned
              transition-all duration-500 ease-in-out
              ${isLarge 
                ? 'px-2 text-base min-h-[60px] chat-input-textarea-large' 
                : 'px-2 text-base min-h-[40px] chat-input-textarea-small'
              }
            `}
          />
        </div>

        {/* Upward Arrow Send Button */}
        <button
          onClick={onSend}
          disabled={disabled || !value.trim()}
          className={`
            flex-shrink-0 transition-all duration-300
            ${isLarge ? 'p-3' : 'p-2'}
            ${value.trim() && !disabled
              ? 'send-button-upward'
              : 'send-button-upward-inactive'
            }
          `}
          title="Send message"
        >
          <ArrowUpIcon className={`arrow-up-icon ${isLarge ? 'w-6 h-6' : 'w-4 h-4'}`} />
        </button>
      </div>
    </div>
  );
};

export default ChatInput;