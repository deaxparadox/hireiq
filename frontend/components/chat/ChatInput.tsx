"use client";

import React, { useRef, useEffect, useState } from 'react';
import { ArrowUp, Mic } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';

interface ChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onKeyPress: (e: React.KeyboardEvent) => void;
  onVoiceClick?: () => void;
  disabled?: boolean;
  placeholder?: string;
  isLarge?: boolean;
}

const ChatInput: React.FC<ChatInputProps> = ({
  value,
  onChange,
  onSend,
  onKeyPress,
  onVoiceClick,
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
  const [dismissVoiceTip, setDismissVoiceTip] = useState(false);
  const showTooltip = !dismissVoiceTip && !hasContent && !disabled;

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
          ${isFocused ? 'ring-2 ring-primary/20 border-primary-light' : ''}
        `}
      >

        {/* Text Input with improved typography */}
        <div className="flex-1 relative">
          <Textarea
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
              transition-all duration-300 ease-out border-0 shadow-none focus-visible:ring-0 rounded-none p-0
              placeholder:transition-opacity placeholder:duration-300
              ${isFocused ? 'placeholder:opacity-60' : 'placeholder:opacity-40'}
              ${isLarge
                ? 'px-2 text-base min-h-[60px] chat-input-textarea-large leading-relaxed'
                : 'px-2 text-base min-h-[40px] chat-input-textarea-small leading-normal'
              }
            `}
          />
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2">
          <div className="relative flex items-center">
            {/* Talk to Akira Button */}
            <Button
              variant="ghost"
              onClick={() => {
                setDismissVoiceTip(true);
                onVoiceClick?.();
              }}
              disabled={disabled}
              className={`
                flex-shrink-0 rounded-full cursor-pointer
                transition-all duration-300 ease-out
                active:scale-95 h-auto w-auto
                ${isLarge ? 'p-3' : 'p-2.5'}
                bg-black/5 hover:bg-primary-light hover:text-primary
                text-muted-foreground hover:shadow-md [&_svg]:size-auto
              `}
              aria-label="Talk to Akira"
            >
              <Mic
                className={`
                  transition-all duration-300
                  ${isLarge ? 'w-5 h-5' : 'w-4 h-4'}
                `}
              />
            </Button>

            {/* Persistent SaaS-Grade Callout */}
            <div className={`
              absolute bottom-full left-1/2 -translate-x-1/2 mb-3 px-3 py-1.5
              text-white text-[12px] font-bold rounded-lg
              transition-all duration-300 whitespace-nowrap z-50 shadow-xl pointer-events-none
              ${showTooltip
                ? 'opacity-100 visible translate-y-0'
                : 'opacity-0 invisible translate-y-2'
              }
            bg-foreground`}>
              Talk to Akira
              <div className="absolute -bottom-1 left-1/2 -translate-x-1/2 w-2 h-2 rotate-45 bg-foreground" />
            </div>
          </div>

          {/* Enhanced Send Button with micro-interactions */}
          <Button
            variant="ghost"
            onClick={onSend}
            disabled={disabled || !hasContent}
            className={`
              flex-shrink-0 rounded-full cursor-pointer
              transition-all duration-300 ease-out
              active:scale-95 h-auto w-auto
              ${isLarge ? 'p-3' : 'p-2.5'}
              ${hasContent && !disabled
                ? 'send-button-upward hover:shadow-lg hover:-translate-y-0.5'
                : 'send-button-upward-inactive cursor-default'
              }
              [&_svg]:size-auto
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
          </Button>
        </div>
      </div>

      {/* Character count indicator for large input */}
      {isLarge && value.length > 100 && (
        <div className={`
          absolute -bottom-6 right-4 text-xs font-medium
          transition-all duration-300
          ${value.length > 500 ? 'text-amber-500' : 'text-muted-foreground'}
        `}>
          {value.length} characters
        </div>
      )}
    </div>
  );
};

export default ChatInput;