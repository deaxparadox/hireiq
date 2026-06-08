'use client';

import React, { useState, useRef, useEffect } from 'react';
import { Send, X, Bot } from 'lucide-react';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';

interface Message {
  role: 'user' | 'assistant';
  content: string;
}

interface ArikaChatPanelProps {
  candidateHash: string;
  roleId: string;
  matchScore: number;
  matchedSkills: string[];
  missingMustHaves: string[];
  candidateData: Record<string, unknown>;
  onClose: () => void;
}

export default function ArikaChatPanel({
  candidateHash,
  roleId,
  matchScore,
  matchedSkills,
  missingMustHaves,
  candidateData,
  onClose,
}: ArikaChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Load history on mount
  useEffect(() => {
    async function loadHistory() {
      try {
        const data = await apiClient<{ history: Message[] }>(
          `/api/employer/arika/history/${candidateHash}`
        );
        if (data?.history?.length) {
          setMessages(data.history);
        }
      } catch {
        // No history yet — start fresh
      }
    }
    loadHistory();
  }, [candidateHash]);

  async function send() {
    const question = input.trim();
    if (!question || loading) return;

    setInput('');
    setMessages((prev) => [...prev, { role: 'user', content: question }]);
    setLoading(true);

    try {
      const data = await apiClient<{ answer: string }>('/api/employer/arika/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          role_id: roleId,
          candidate_hash: candidateHash,
          question,
          match_score: matchScore,
          matched_skills: matchedSkills,
          missing_must_haves: missingMustHaves,
          candidate_data: candidateData,
        }),
      });
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: data.answer || 'No response.' },
      ]);
    } catch (e) {
      debugError('ArikaChatPanel.send:', e);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: 'Something went wrong. Please try again.' },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-80 border border-border-light rounded-lg bg-muted/30 overflow-hidden">

      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-border-light bg-card">
        <div className="flex items-center gap-2">
          <Bot size={14} className="text-primary" />
          <span className="text-xs font-semibold text-foreground">Ask Arika about this candidate</span>
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={onClose}
          className="h-auto w-auto p-1 text-muted-foreground hover:text-foreground [&_svg]:size-auto"
          aria-label="Close"
        >
          <X size={14} />
        </Button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-3 py-2 flex flex-col gap-2">
        {messages.length === 0 && (
          <p className="text-xs text-muted-foreground text-center mt-4">
            Ask anything about this candidate — fit, risks, conversation angle.
          </p>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`text-xs px-2.5 py-1.5 rounded-lg max-w-[85%] leading-relaxed ${
                m.role === 'user'
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-card border border-border-light text-foreground'
              }`}
            >
              {m.content}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="text-xs px-2.5 py-1.5 bg-card border border-border-light rounded-lg text-muted-foreground">
              Arika is thinking…
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="flex items-center gap-2 px-3 py-2 border-t border-border-light bg-card">
        <Input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && send()}
          placeholder="e.g. Why is this candidate a good fit?"
          className="flex-1 h-auto text-xs bg-muted/50 border-border-light px-2.5 py-1.5"
          disabled={loading}
        />
        <Button
          size="icon"
          onClick={send}
          disabled={!input.trim() || loading}
          className="h-auto w-auto p-1.5 disabled:opacity-40 [&_svg]:size-auto"
          aria-label="Send"
        >
          <Send size={13} />
        </Button>
      </div>
    </div>
  );
}
