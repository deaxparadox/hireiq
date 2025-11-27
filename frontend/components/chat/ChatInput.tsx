"use client";

import React, { useRef, useEffect, useState } from 'react';
import { ArrowUp, Sparkles } from 'lucide-react';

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
  const [isFocused, setIsFocused] = useState(false);

  // Auto-resize textarea with smooth transition
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      const maxHeight = isLarge ? 200 : 120;
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, maxHeight) + 'px';
    }
  }, [value, isLarge]);

  const hasContent = value.trim().length > 0;

  return (
    <div className="relative w-full">
      {/* Input Container with enhanced focus state */}
      <div
        className={`
          relative flex items-end gap-3 transition-all duration-500 ease-out
          ${isLarge
            ? 'p-4 shadow-2xl border-2 chat-input-container-large'
            : 'p-3 shadow-lg border chat-input-container-small'
          }
          ${isFocused ? 'ring-2 ring-indigo-500/20 border-indigo-300' : ''}
        `}
      >
        {/* Subtle AI indicator for large input */}
        {isLarge && (
          <div className={`
            absolute left-4 top-4 flex items-center gap-1.5 text-xs font-medium
            transition-all duration-300
            ${isFocused || hasContent ? 'opacity-0 -translate-y-2' : 'opacity-50'}
          `}>
            <Sparkles className="w-3 h-3 text-indigo-500" />
            <span className="text-gray-400">AI-powered career advisor</span>
          </div>
        )}

        {/* Text Input with improved typography */}
        <div className="flex-1 relative">
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyPress={onKeyPress}
            onFocus={() => setIsFocused(true)}
            onBlur={() => setIsFocused(false)}
            placeholder={placeholder}
            disabled={disabled}
            rows={1}
            className={`
              w-full resize-none bg-transparent chat-input-textarea-aligned
              transition-all duration-300 ease-out
              placeholder:transition-opacity placeholder:duration-300
              ${isFocused ? 'placeholder:opacity-60' : 'placeholder:opacity-40'}
              ${isLarge
                ? 'px-2 text-base min-h-[60px] chat-input-textarea-large leading-relaxed'
                : 'px-2 text-base min-h-[40px] chat-input-textarea-small leading-normal'
              }
            `}
          />
        </div>

        {/* Enhanced Send Button with micro-interactions */}
        <button
          onClick={onSend}
          disabled={disabled || !hasContent}
          className={`
            flex-shrink-0 rounded-xl
            transition-all duration-300 ease-out
            transform active:scale-95
            ${isLarge ? 'p-3' : 'p-2.5'}
            ${hasContent && !disabled
              ? 'send-button-upward hover:shadow-lg hover:-translate-y-0.5'
              : 'send-button-upward-inactive'
            }
          `}
          title="Send message (Enter)"
          aria-label="Send message"
        >
          <ArrowUp
            className={`
              transition-all duration-300
              ${isLarge ? 'w-5 h-5' : 'w-4 h-4'}
              ${hasContent && !disabled ? 'stroke-[2.5]' : 'stroke-2'}
            `}
          />
        </button>
      </div>

      {/* Character count indicator for large input */}
      {isLarge && value.length > 100 && (
        <div className={`
          absolute -bottom-6 right-4 text-xs font-medium
          transition-all duration-300
          ${value.length > 500 ? 'text-amber-500' : 'text-gray-400'}
        `}>
          {value.length} characters
        </div>
      )}
    </div>
  );
};

export default ChatInput;