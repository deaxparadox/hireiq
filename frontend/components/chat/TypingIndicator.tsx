"use client";

import React from 'react';
import { Sparkles } from 'lucide-react';

const TypingIndicator = () => {
  return (
    <div className="w-full animate-in fade-in slide-in-from-bottom-2 duration-300">
      <div className="flex gap-4 w-full">
        {/* Avatar with subtle pulse animation */}
        <div className="flex-shrink-0 mt-1">
          <div className="w-8 h-8 rounded-full border flex items-center justify-center
            typing-indicator-container relative">
            <Sparkles className="w-4 h-4 text-indigo-500" strokeWidth={2} />
            {/* Subtle glow effect */}
            <div className="absolute inset-0 rounded-full bg-indigo-500/10 animate-pulse" />
          </div>
        </div>

        {/* Enhanced Typing Animation */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center">
            <div className="inline-flex items-center gap-3 px-4 py-3 rounded-2xl
              bg-gray-50 border border-gray-100">
              {/* Animated dots with staggered timing */}
              <div className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-indigo-400 animate-typing-dot-1" />
                <span className="w-2 h-2 rounded-full bg-indigo-400 animate-typing-dot-2" />
                <span className="w-2 h-2 rounded-full bg-indigo-400 animate-typing-dot-3" />
              </div>
              {/* Optional thinking text */}
              <span className="text-xs text-gray-400 font-medium tracking-wide">
                Thinking
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TypingIndicator;