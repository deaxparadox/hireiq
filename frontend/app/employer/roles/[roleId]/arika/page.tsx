'use client';

import React, { useEffect, useRef, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { ArrowLeft, Mic, MicOff, Loader2, Send } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useEmployerLiveKit, type TranscriptEntry } from '@/hooks/employer/useEmployerLiveKit';
import { useEmployerPostVoice } from '@/hooks/employer/useEmployerPostVoice';
import { useAuth } from '@/hooks/useAuth';
import { apiClient } from '@/lib/apiClient';
import { debugError } from '@/lib/debugLog';

interface LogEntry {
  id: number;
  text: string;
  speaker: 'arika' | 'user' | 'system';
}

let _logId = 0;
function mkEntry(text: string, speaker: LogEntry['speaker']): LogEntry {
  return { id: ++_logId, text, speaker };
}

export default function ArikaIntakePage() {
  const params = useParams();
  const router = useRouter();
  const roleId = params?.roleId as string;
  const { session } = useAuth();

  const [roleTitle, setRoleTitle] = useState('');
  const [log, setLog] = useState<LogEntry[]>([]);
  const [pendingText, setPendingText] = useState<{ speaker: 'user' | 'arika'; text: string } | null>(null);
  const [sessionEnded, setSessionEnded] = useState(false);
  const logBottomRef = useRef<HTMLDivElement>(null);
  const transcriptBottomRef = useRef<HTMLDivElement>(null);
  const connectedRef = useRef(false);

  const { enrichedJD, pollStatus, startPolling, reset } = useEmployerPostVoice();

  function appendLog(text: string, speaker: LogEntry['speaker']) {
    setLog((prev) => [...prev, mkEntry(text, speaker)]);
  }

  const handleTranscript = (entry: TranscriptEntry) => {
    if (entry.final) {
      setPendingText(null);
      setLog((prev) => [...prev, mkEntry(entry.text, entry.speaker)]);
    } else {
      setPendingText({ speaker: entry.speaker, text: entry.text });
    }
  };

  const handleSessionEnd = (rid: string) => {
    setSessionEnded(true);
    setPendingText(null);
    appendLog('Session ended. Processing your role requirements…', 'system');
    startPolling(rid);
  };

  const {
    isConnected, isConnecting, error,
    isMuted, isSpeaking, isAgentSpeaking,
    connect, disconnect, toggleMicrophone,
  } = useEmployerLiveKit(handleSessionEnd, handleTranscript);

  // Load role title
  useEffect(() => {
    if (!roleId) return;
    apiClient<{ title: string }>(`/api/employer/roles/${roleId}`)
      .then((r) => setRoleTitle(r.title))
      .catch((e) => debugError('arika page: role fetch', e));
  }, [roleId]);

  // Auto-connect
  useEffect(() => {
    if (!roleId || !session?.user || connectedRef.current) return;
    connectedRef.current = true;
    const orgId = (session.user as { org_id?: string }).org_id ?? '';
    appendLog("Hi! I'm Arika, your AI hiring partner. I'll guide you through a few questions to build a high-quality role brief.", 'arika');
    connect(roleId, orgId).catch((err) => {
      appendLog('Could not connect. Please check your microphone and try again.', 'system');
      debugError('arika connect failed', err);
    });
  }, [roleId, session]);

  // Log voice state changes
  const prevAgentSpeaking = useRef(false);
  const prevUserSpeaking = useRef(false);

  useEffect(() => {
    if (isConnecting) return;
    if (isAgentSpeaking && !prevAgentSpeaking.current) {
      appendLog('Arika is speaking…', 'system');
    }
    if (isSpeaking && !prevUserSpeaking.current) {
      appendLog('You are speaking…', 'system');
    }
    prevAgentSpeaking.current = isAgentSpeaking;
    prevUserSpeaking.current = isSpeaking;
  }, [isAgentSpeaking, isSpeaking, isConnecting]);

  // Redirect after enriched_jd is ready
  useEffect(() => {
    if (pollStatus === 'done' && enrichedJD) {
      setTimeout(() => {
        disconnect().then(() => {
          reset();
          router.push(`/employer/roles/${roleId}`);
        });
      }, 1500);
    }
  }, [pollStatus, enrichedJD, roleId, router, disconnect, reset]);

  // Auto-scroll logs
  useEffect(() => {
    logBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    transcriptBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [log]);

  const handleEnd = async () => {
    await disconnect();
    reset();
    router.push(`/employer/roles/${roleId}`);
  };

  const statusLabel = isConnecting ? 'Connecting…'
    : !isConnected ? 'Starting…'
    : isAgentSpeaking ? 'Arika is speaking'
    : isSpeaking ? 'You are speaking'
    : sessionEnded ? 'Session ended'
    : 'Listening…';

  const statusDotClass = isAgentSpeaking ? 'bg-primary animate-pulse'
    : isSpeaking ? 'bg-green-500 animate-pulse'
    : isConnected && !sessionEnded ? 'bg-green-400'
    : 'bg-muted-foreground';

  return (
    <div className="flex flex-col w-full h-full overflow-hidden">

      {/* Header */}
      <div className="flex items-center gap-3 px-6 py-4 border-b border-border shrink-0">
        <Link
          href={`/employer/roles/${roleId}`}
          className="text-muted-foreground hover:text-foreground transition-colors"
          onClick={(e) => { if (isConnected && !sessionEnded) { e.preventDefault(); handleEnd(); } }}
        >
          <ArrowLeft size={18} />
        </Link>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-foreground">Role Intake with Arika</p>
          {roleTitle && <p className="text-xs text-muted-foreground truncate">{roleTitle}</p>}
        </div>
        <div className="flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full shrink-0 ${statusDotClass}`} />
          <span className="text-xs text-muted-foreground">{statusLabel}</span>
        </div>
      </div>

      {/* Body — chat left + transcript right */}
      <div className="flex flex-1 min-h-0">

        {/* Chat panel */}
        <div className="flex flex-col flex-1 min-w-0 border-r border-border">
          <div className="flex-1 overflow-y-auto px-6 py-5 flex flex-col gap-4">

            {/* Chat messages — all finalized transcript entries */}
            {log.filter(e => e.speaker !== 'system').map((entry) => (
              entry.speaker === 'arika' ? (
                <div key={entry.id} className="flex items-start gap-3 max-w-lg">
                  <div className="h-8 w-8 rounded-full overflow-hidden border border-border shrink-0">
                    <Image src="/akira.png" alt="Arika" width={32} height={32} className="object-cover" />
                  </div>
                  <div className="bg-card border border-border rounded-2xl rounded-tl-none px-4 py-2.5">
                    <p className="text-xs font-semibold text-primary mb-1">Arika</p>
                    <p className="text-sm text-foreground leading-relaxed">{entry.text}</p>
                  </div>
                </div>
              ) : (
                <div key={entry.id} className="flex items-start gap-3 max-w-lg self-end flex-row-reverse">
                  <div className="h-8 w-8 rounded-full bg-muted border border-border flex items-center justify-center text-xs font-semibold text-muted-foreground shrink-0">
                    You
                  </div>
                  <div className="bg-primary text-primary-foreground rounded-2xl rounded-tr-none px-4 py-2.5">
                    <p className="text-sm leading-relaxed">{entry.text}</p>
                  </div>
                </div>
              )
            ))}

            {/* In-progress (non-final) transcript */}
            {pendingText && (
              pendingText.speaker === 'arika' ? (
                <div className="flex items-start gap-3 max-w-lg opacity-60">
                  <div className="h-8 w-8 rounded-full overflow-hidden border border-border shrink-0">
                    <Image src="/akira.png" alt="Arika" width={32} height={32} className="object-cover" />
                  </div>
                  <div className="bg-card border border-border rounded-2xl rounded-tl-none px-4 py-2.5">
                    <p className="text-xs font-semibold text-primary mb-1">Arika</p>
                    <p className="text-sm text-foreground leading-relaxed italic">{pendingText.text}</p>
                  </div>
                </div>
              ) : (
                <div className="flex items-start gap-3 max-w-lg self-end flex-row-reverse opacity-60">
                  <div className="h-8 w-8 rounded-full bg-muted border border-border flex items-center justify-center text-xs font-semibold text-muted-foreground shrink-0">
                    You
                  </div>
                  <div className="bg-primary text-primary-foreground rounded-2xl rounded-tr-none px-4 py-2.5">
                    <p className="text-sm leading-relaxed italic">{pendingText.text}</p>
                  </div>
                </div>
              )
            )}

            {/* Voice activity indicator when no pending text */}
            {isConnected && !sessionEnded && !pendingText && (
              <div className="flex items-center gap-2 ml-11">
                {isAgentSpeaking ? (
                  <div className="flex items-center gap-1.5 text-xs text-primary">
                    <div className="flex gap-0.5 items-end h-4">
                      {[1,2,3,4].map(i => (
                        <div key={i} className="w-0.5 bg-primary rounded-full animate-bounce" style={{ height: `${8 + i * 3}px`, animationDelay: `${i * 0.1}s` }} />
                      ))}
                    </div>
                    Speaking
                  </div>
                ) : (
                  <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
                    Listening…
                  </div>
                )}
              </div>
            )}

            {/* Processing state */}
            {sessionEnded && pollStatus === 'polling' && (
              <div className="flex items-center gap-2 ml-11 text-sm text-muted-foreground">
                <Loader2 size={14} className="animate-spin" />
                Processing your role requirements…
              </div>
            )}
            {sessionEnded && pollStatus === 'done' && enrichedJD && (
              <div className="ml-11 flex items-center gap-2 text-sm text-green-600 font-medium">
                ✓ Role brief ready — redirecting…
              </div>
            )}

            {error && (
              <div className="mx-auto text-xs text-destructive bg-destructive/10 px-3 py-2 rounded-lg">
                {error}
              </div>
            )}

            <div ref={logBottomRef} />
          </div>

          {/* Input bar */}
          <div className="shrink-0 border-t border-border px-6 py-4 flex items-center gap-3">
            <div className="flex-1 flex items-center gap-2 bg-muted/40 border border-border rounded-xl px-4 py-2.5">
              <input
                type="text"
                placeholder="Type a message or press the mic to speak…"
                disabled
                className="flex-1 bg-transparent text-sm text-muted-foreground placeholder:text-muted-foreground/60 outline-none cursor-not-allowed"
              />
              <button disabled className="text-muted-foreground/40">
                <Send size={16} />
              </button>
            </div>
            <Button
              variant={isMuted ? 'outline' : 'default'}
              size="icon"
              className="h-11 w-11 shrink-0 rounded-xl"
              onClick={toggleMicrophone}
              disabled={!isConnected || sessionEnded}
              aria-label={isMuted ? 'Unmute' : 'Mute'}
            >
              {isMuted ? <MicOff size={18} /> : <Mic size={18} />}
            </Button>
            <Button
              variant="destructive"
              onClick={handleEnd}
              disabled={sessionEnded && pollStatus === 'polling'}
              className="shrink-0 px-5"
            >
              End session
            </Button>
          </div>
        </div>

        {/* Transcript panel */}
        <div className="w-72 shrink-0 flex flex-col bg-muted/20">
          <div className="px-4 py-3.5 border-b border-border">
            <p className="text-xs font-semibold text-foreground uppercase tracking-wide">Transcript</p>
          </div>
          <div className="flex-1 overflow-y-auto px-4 py-3 flex flex-col gap-2">
            {log.map((entry) => (
              <div key={entry.id} className="text-xs leading-relaxed">
                {entry.speaker === 'arika' && <span className="font-semibold text-primary">Arika  </span>}
                {entry.speaker === 'user' && <span className="font-semibold text-foreground">You  </span>}
                <span className={entry.speaker === 'system' ? 'text-muted-foreground italic' : 'text-foreground'}>
                  {entry.text}
                </span>
              </div>
            ))}
            {pendingText && (
              <div className="text-xs leading-relaxed opacity-60 italic">
                {pendingText.speaker === 'arika'
                  ? <span className="font-semibold text-primary not-italic">Arika  </span>
                  : <span className="font-semibold text-foreground not-italic">You  </span>
                }
                <span className="text-foreground">{pendingText.text}</span>
              </div>
            )}
            {isConnected && !sessionEnded && !pendingText && (
              <p className="text-xs text-muted-foreground italic animate-pulse mt-1">Listening…</p>
            )}
            <div ref={transcriptBottomRef} />
          </div>
        </div>

      </div>
    </div>
  );
}
