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
      <div
        className={`
          relative overflow-hidden border bg-white transition-all duration-300 ease-out
          rounded-[28px] shadow-[0_16px_40px_rgba(15,23,42,0.08)]
          ${isLarge ? 'px-5 pt-3.5 pb-3' : 'px-4 pt-2.5 pb-2'}
          ${isFocused
            ? 'border-primary/35 ring-2 ring-primary/10 shadow-[0_20px_44px_rgba(37,137,201,0.12)]'
            : 'border-border hover:border-border/80'
          }
        `}
      >
        <div className="flex flex-col">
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
              w-full resize-none border-0 bg-transparent shadow-none focus-visible:ring-0 rounded-none p-0
              text-foreground
              placeholder:transition-opacity placeholder:duration-300
              ${isFocused ? 'placeholder:opacity-60' : 'placeholder:opacity-50'}
              ${isLarge
                ? 'min-h-[64px] text-[17px] leading-relaxed'
                : 'min-h-[34px] text-[15px] leading-normal'
              }
            `}
          />

          <div className="flex items-center justify-end gap-2">
            <div className="relative flex items-center">
              <Button
                variant="ghost"
                onClick={() => {
                  setDismissVoiceTip(true);
                  onVoiceClick?.();
                }}
                disabled={disabled}
                className={`
                  h-10 w-10 flex-shrink-0 rounded-full border p-0 cursor-pointer
                  transition-all duration-300 ease-out active:scale-95
                  bg-background shadow-sm [&_svg]:size-auto
                  ${disabled
                    ? 'border-border text-muted-foreground/50'
                    : 'border-border text-foreground hover:border-primary/25 hover:text-primary hover:shadow-md'
                  }
                `}
                aria-label="Talk to Akira"
              >
                <Mic className="h-4 w-4" />
              </Button>

              <div className={`
                absolute right-full top-1/2 mr-3 -translate-y-1/2 px-3 py-1.5
                text-white text-[12px] font-bold rounded-lg
                transition-all duration-300 whitespace-nowrap z-50 shadow-xl pointer-events-none
                ${showTooltip
                  ? 'opacity-100 visible translate-x-0'
                  : 'opacity-0 invisible translate-x-2'
                }
              bg-foreground`}>
                Talk to Akira
                <div className="absolute right-[-4px] top-1/2 h-2 w-2 -translate-y-1/2 rotate-45 bg-foreground" />
              </div>
            </div>

            <Button
              variant="ghost"
              onClick={onSend}
              disabled={disabled || !hasContent}
              className={`
                h-10 w-10 flex-shrink-0 rounded-full p-0 transition-all duration-300 ease-out
                active:scale-95 border [&_svg]:size-auto
                ${hasContent && !disabled
                  ? 'border-primary/18 bg-primary/[0.08] text-primary hover:bg-primary/[0.12] hover:border-primary/28'
                  : 'border-border bg-background text-muted-foreground/55 hover:bg-background'
                }
              `}
              title="Send message (Enter)"
              aria-label="Send message"
            >
              <ArrowUp className="h-4 w-4" />
            </Button>
          </div>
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