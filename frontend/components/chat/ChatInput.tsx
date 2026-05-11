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
  const showLargeIdlePrompt = isLarge && !hasContent && !isFocused;
  const [dismissVoiceTip, setDismissVoiceTip] = useState(false);
  const showTooltip = !dismissVoiceTip && !hasContent && !disabled;

  return (
    <div className="relative w-full">
      <div
        className={`
          relative overflow-hidden border bg-card/95 backdrop-blur-sm transition-all duration-300 ease-out
          rounded-3xl [box-shadow:0_12px_30px_var(--color-panel-shadow-elevated)]
          ${isLarge ? 'px-4 pt-3 pb-2.5 sm:px-5 sm:pt-4 sm:pb-3.5' : 'px-3 pt-2.5 pb-2 sm:px-4 sm:pt-3 sm:pb-2.5'}
          ${isFocused
            ? 'border-primary/30 ring-2 ring-primary/10 [box-shadow:0_16px_36px_var(--color-accent-shadow-soft)]'
            : 'border-border/70 hover:border-border'
          }
        `}
      >
        <div className="flex flex-col">
          <div className="relative">
            <Textarea
              ref={textareaRef}
              value={value}
              onChange={(e) => onChange(e.target.value)}
              onKeyPress={onKeyPress}
              onFocus={() => setIsFocused(true)}
              onBlur={() => setIsFocused(false)}
              placeholder={showLargeIdlePrompt ? '' : placeholder}
              disabled={disabled}
              rows={1}
              className={`
                w-full resize-none border-0 bg-transparent shadow-none focus-visible:ring-0 rounded-none p-0
                text-left text-foreground
                placeholder:transition-opacity placeholder:duration-300
                ${isFocused ? 'placeholder:opacity-60' : 'placeholder:opacity-50'}
                ${isLarge
                  ? 'min-h-[56px] text-[17px] leading-relaxed'
                  : 'min-h-[30px] text-[14.5px] leading-normal'
                }
              `}
            />

            {showLargeIdlePrompt && (
              <span className="pointer-events-none absolute left-0 top-1/2 -translate-y-1/2 text-[17px] leading-relaxed text-muted-foreground/80">
                {placeholder}
              </span>
            )}
          </div>

          <div className="mt-2 flex items-center justify-between gap-3">
            <div className="pl-1 text-[11px] font-medium text-muted-foreground">
              {isLarge ? 'Press Enter to send' : 'Enter to send'}
            </div>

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
                    h-9 w-9 flex-shrink-0 rounded-full border p-0 cursor-pointer
                    transition-all duration-300 ease-out active:scale-95
                    bg-background/90 [&_svg]:size-auto
                    ${disabled
                      ? 'border-border text-muted-foreground/50'
                      : 'border-border/80 text-foreground hover:border-primary/25 hover:text-primary'
                    }
                  `}
                  aria-label="Talk to Akira"
                >
                  <Mic className="h-4 w-4" />
                </Button>

                {/* Audit F4: tooltip used `absolute right-full` which overflowed
                    off the left edge on narrow viewports. Now anchored above the
                    button on <sm screens (top-full + mt) and shifted left of it
                    from sm upward (the original desktop layout). */}
                <div className={`
                  absolute z-50 px-3 py-1.5
                  text-white text-[12px] font-bold rounded-lg
                  transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none
                  bottom-full mb-2 right-0
                  sm:bottom-auto sm:mb-0 sm:right-full sm:top-1/2 sm:mr-3 sm:-translate-y-1/2
                  ${showTooltip
                    ? 'opacity-100 visible translate-x-0'
                    : 'opacity-0 invisible translate-x-2'
                  }
                bg-foreground`}>
                  Talk to Akira
                  {/* Arrow: points down on <sm (under tooltip), points right on sm+ (between tooltip + button) */}
                  <div className="absolute right-3 bottom-[-4px] sm:right-[-4px] sm:bottom-auto sm:top-1/2 sm:-translate-y-1/2 h-2 w-2 rotate-45 bg-foreground" />
                </div>
              </div>

              <Button
                variant="ghost"
                onClick={onSend}
                disabled={disabled || !hasContent}
                className={`
                  h-9 w-9 flex-shrink-0 rounded-full p-0 transition-all duration-300 ease-out
                  active:scale-95 border [&_svg]:size-auto
                  ${hasContent && !disabled
                    ? 'border-primary/20 bg-primary text-primary-foreground hover:bg-primary-hover'
                    : 'border-border/80 bg-background/90 text-muted-foreground/55 hover:bg-background/90'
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

export default React.memo(ChatInput);