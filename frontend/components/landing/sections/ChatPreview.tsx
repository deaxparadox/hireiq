import React from 'react';
import { ArrowUpIcon } from '../icons/LandingIcons';

function MicIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <path d="M12 14a3 3 0 0 0 3-3V7a3 3 0 0 0-6 0v4a3 3 0 0 0 3 3z" />
      <path d="M19 11a7 7 0 0 1-14 0" />
      <path d="M12 18v3" />
      <path d="M8 21h8" />
    </svg>
  );
}

export default function ChatPreview() {
  return (
    <div className="showcase-chat" aria-label="Chat preview">
      <div className="showcase-chat-top">
        <div className="showcase-chat-title">
          <span className="showcase-chat-dot" aria-hidden="true" />
          Chat with Akira
        </div>
        <div className="showcase-chat-subtitle">Career copilot · real-time matching</div>
      </div>

      <div className="showcase-chat-messages">
        <div className="showcase-msg showcase-msg-bot">
          <div className="showcase-msg-meta">
            <div className="showcase-avatar">🐱</div>
            <span className="showcase-name">Akira</span>
          </div>
          <div className="showcase-msg-text">
            Tell me your current role, target location, and 2–3 companies you admire — I’ll map your trajectory and shortlist high-fit teams.
          </div>
          <div className="showcase-suggestions" aria-label="Suggested prompts">
            <button type="button" className="showcase-chip">Find product roles in Amsterdam</button>
            <button type="button" className="showcase-chip">What companies match my trajectory?</button>
            <button type="button" className="showcase-chip">Build an outreach plan</button>
          </div>
        </div>

        <div className="showcase-msg showcase-msg-user">
          <div className="showcase-user-bubble">
            I’m a PM in fintech. I want Series A/B teams in Amsterdam or Berlin.
          </div>
        </div>

        <div className="showcase-msg showcase-msg-bot">
          <div className="showcase-msg-meta">
            <div className="showcase-avatar">🐱</div>
            <span className="showcase-name">Akira</span>
          </div>
          <div className="showcase-msg-text">
            Great — I’ll prioritise product-led companies with strong distribution and clear PM ownership. Want a shortlist of 10 with direct hiring contacts?
          </div>
        </div>
      </div>

      <div className="showcase-chat-input">
        <div className="showcase-input-shell" role="group" aria-label="Message input">
          <div className="showcase-placeholder">Tell Akira about your career…</div>
          <div className="showcase-actions">
            <button type="button" className="showcase-icon-btn" aria-label="Talk to Akira">
              <MicIcon />
            </button>
            <button type="button" className="showcase-send-btn" aria-label="Send message">
              <ArrowUpIcon />
            </button>
          </div>
        </div>
        <div className="showcase-input-hint">Press Enter to send · Shift+Enter for newline</div>
      </div>
    </div>
  );
}

