"use client";

import React, { useRef, useEffect, useState } from 'react';
import { ArrowUp } from 'lucide-react';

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
      <div
        className={
          isLarge
            ? 'chat-input-container-large relative flex items-end gap-3 px-5 py-4'
            : 'chat-input-container-small relative flex items-end gap-3 px-4 py-3'
        }
      >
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
            className={
              isLarge
                ? 'w-full resize-none bg-transparent border-0 outline-none text-base leading-relaxed min-h-[80px]'
                : 'w-full resize-none bg-transparent border-0 outline-none text-[15px] leading-normal min-h-[24px]'
            }
          />
        </div>

        <button
          onClick={onSend}
          disabled={disabled || !hasContent}
          className={
            hasContent && !disabled
              ? 'send-button-upward flex-shrink-0 transition-transform duration-150 active:scale-95'
              : 'send-button-upward-inactive flex-shrink-0'
          }
          title="Send message (Enter)"
          aria-label="Send message"
        >
          <ArrowUp
            className={
              isLarge
                ? 'w-5 h-5'
                : 'w-4 h-4'
            }
            strokeWidth={hasContent && !disabled ? 2.5 : 2}
          />
        </button>
      </div>

      {isLarge && value.length > 100 && (
        <div
          className={`absolute -bottom-6 right-4 text-xs font-medium transition-colors duration-300 ${
            value.length > 500 ? 'text-warning' : 'text-muted'
          }`}
        >
          {value.length} characters
        </div>
      )}
    </div>
  );
};

export default ChatInput;
