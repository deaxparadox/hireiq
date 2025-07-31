"use client";

import React from 'react';
import { SparklesIcon } from '@heroicons/react/24/outline';

const TypingIndicator = () => {
  return (
    <div className="w-full">
      <div className="flex gap-4 w-full">
        {/* Avatar */}
        <div className="flex-shrink-0 mt-1">
          <div className="w-8 h-8 rounded-full border flex items-center justify-center typing-indicator-container">
            <SparklesIcon className="w-4 h-4" />
          </div>
        </div>

        {/* Typing Animation */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center">
            <div className="inline-flex items-center px-4 py-3 rounded-lg typing-indicator-bubble">
              <div className="flex space-x-1">
                <div className="w-2 h-2 rounded-full animate-bounce typing-indicator-dots typing-indicator-dot-1"></div>
                <div className="w-2 h-2 rounded-full animate-bounce typing-indicator-dots typing-indicator-dot-2"></div>
                <div className="w-2 h-2 rounded-full animate-bounce typing-indicator-dots typing-indicator-dot-3"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TypingIndicator;