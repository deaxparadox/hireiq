'use client';

// Employer-specific LiveKit hook.
// Never imports from hooks/useLiveKit — isolated context (ISSUE-11).
// Token endpoint: /api/employer/livekit/token (not /livekit/token).

import { useState, useCallback, useRef, useEffect } from 'react';
import { apiClient } from '@/lib/apiClient';
import { debugLog, debugError } from '@/lib/debugLog';

export type EmployerPostVoiceStatus = 'idle' | 'updating' | 'done' | 'timeout';

export interface UseEmployerLiveKitReturn {
  isConnected: boolean;
  isConnecting: boolean;
  error: string | null;
  isMuted: boolean;
  isSpeaking: boolean;
  isAgentSpeaking: boolean;
  postVoiceStatus: EmployerPostVoiceStatus;
  connect: (roleId: string, orgId: string) => Promise<void>;
  disconnect: () => Promise<void>;
  toggleMicrophone: () => void;
}

const POLL_INTERVAL_MS = 5_000;
const POLL_TIMEOUT_MS = 60_000;

export type TranscriptEntry = { speaker: 'user' | 'arika'; text: string; final: boolean };

export function useEmployerLiveKit(
  onSessionEnd?: (roleId: string) => void,
  onTranscript?: (entry: TranscriptEntry) => void
): UseEmployerLiveKitReturn {
  const [isConnected, setIsConnected] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isMuted, setIsMuted] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isAgentSpeaking, setIsAgentSpeaking] = useState(false);
  const [postVoiceStatus, setPostVoiceStatusState] = useState<EmployerPostVoiceStatus>('idle');

  const roomRef = useRef<import('livekit-client').Room | null>(null);
  const audioElementsRef = useRef<HTMLAudioElement[]>([]);
  const inflightRef = useRef<Promise<void> | null>(null);
  const pollIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const pollTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const postVoiceStatusRef = useRef<EmployerPostVoiceStatus>('idle');
  const currentRoleIdRef = useRef<string | null>(null);

  const setPostVoiceStatus = (s: EmployerPostVoiceStatus) => {
    postVoiceStatusRef.current = s;
    setPostVoiceStatusState(s);
  };

  const clearPolling = () => {
    if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    if (pollTimeoutRef.current) clearTimeout(pollTimeoutRef.current);
    pollIntervalRef.current = null;
    pollTimeoutRef.current = null;
  };

  const startPostVoicePolling = (roleId: string) => {
    setPostVoiceStatus('updating');
    const startedAt = Date.now();

    pollIntervalRef.current = setInterval(async () => {
      try {
        const role = await apiClient<{ enriched_jd: object | null }>(`/api/employer/roles/${roleId}`);
        if (role?.enriched_jd) {
          clearPolling();
          setPostVoiceStatus('done');
          onSessionEnd?.(roleId);
          setTimeout(() => setPostVoiceStatus('idle'), 3_000);
        }
      } catch {
        // polling is best-effort
      }
    }, POLL_INTERVAL_MS);

    pollTimeoutRef.current = setTimeout(() => {
      if (postVoiceStatusRef.current === 'updating') {
        clearPolling();
        setPostVoiceStatus('timeout');
        setTimeout(() => setPostVoiceStatus('idle'), 5_000);
      }
    }, POLL_TIMEOUT_MS);
  };

  const connect = useCallback(async (roleId: string, orgId: string) => {
    if (inflightRef.current) return inflightRef.current;
    if (roomRef.current) return;

    setIsConnecting(true);
    setError(null);
    currentRoleIdRef.current = roleId;

    const promise = (async () => {
      try {
        const roomName = `employer-${orgId}-${roleId}`;

        const tokenData = await apiClient<{ token: string }>(
          `/api/employer/livekit/token`,
          { method: 'POST', body: JSON.stringify({ role_id: roleId }) }
        );
        if (!tokenData?.token) throw new Error('Failed to get voice call token.');

        const livekitUrl = process.env.NEXT_PUBLIC_LIVEKIT_URL;
        if (!livekitUrl) throw new Error('NEXT_PUBLIC_LIVEKIT_URL not configured.');

        const { Room, RoomEvent } = await import('livekit-client');
        const room = new Room({ adaptiveStream: true, dynacast: true });

        room.on(RoomEvent.ParticipantConnected, () => {
          room.localParticipant.setMicrophoneEnabled(true);
          setIsMuted(false);
        });

        room.on(RoomEvent.ActiveSpeakersChanged, (speakers) => {
          setIsSpeaking(speakers.some(p => p.isLocal));
          setIsAgentSpeaking(speakers.some(p => !p.isLocal));
        });

        room.on(RoomEvent.Disconnected, () => {
          debugLog('useEmployerLiveKit: room disconnected');
          setIsConnected(false);
          roomRef.current = null;
          audioElementsRef.current.forEach((el) => {
            try { el.pause(); el.srcObject = null; el.remove(); } catch {}
          });
          audioElementsRef.current = [];
          const rid = currentRoleIdRef.current;
          if (rid) startPostVoicePolling(rid);
        });

        const attachAudio = (track: import('livekit-client').Track) => {
          if (track.kind !== 'audio') return;
          const audioEl = document.createElement('audio');
          audioEl.autoplay = true;
          track.attach(audioEl);
          audioEl.style.display = 'none';
          document.body.appendChild(audioEl);
          audioElementsRef.current.push(audioEl);
        };

        room.on(RoomEvent.TrackSubscribed, attachAudio);

        room.on(RoomEvent.TranscriptionReceived, (segments, participant) => {
          segments.forEach((seg) => {
            if (!seg.text?.trim()) return;
            const speaker = participant?.isLocal ? 'user' : 'arika';
            onTranscript?.({ speaker, text: seg.text.trim(), final: seg.final });
          });
        });

        await room.connect(livekitUrl, tokenData.token);

        // Backfill tracks already subscribed before handler was registered
        room.remoteParticipants.forEach((participant) => {
          participant.audioTrackPublications.forEach((pub) => {
            if (pub.track) attachAudio(pub.track);
          });
        });
        await room.localParticipant.setMicrophoneEnabled(true);

        roomRef.current = room;
        setIsConnected(true);
        setError(null);
      } catch (err) {
        debugError('useEmployerLiveKit.connect:', err);
        setError(err instanceof Error ? err.message : 'Failed to connect');
        setIsConnected(false);
        roomRef.current = null;
        throw err;
      } finally {
        setIsConnecting(false);
        inflightRef.current = null;
      }
    })();

    inflightRef.current = promise;
    return promise;
  }, []);

  const disconnect = useCallback(async () => {
    if (roomRef.current) {
      try {
        roomRef.current.disconnect();
        roomRef.current = null;
        setIsConnected(false);
        setIsMuted(false);
      } catch (err) {
        debugError('useEmployerLiveKit.disconnect:', err);
      }
    }
  }, []);

  const toggleMicrophone = useCallback(() => {
    if (!roomRef.current) return;
    const next = !isMuted;
    roomRef.current.localParticipant.setMicrophoneEnabled(!next).catch(
      (err) => debugError('useEmployerLiveKit.toggleMic:', err)
    );
    setIsMuted(next);
  }, [isMuted]);

  useEffect(() => {
    return () => {
      clearPolling();
      roomRef.current?.disconnect();
    };
  }, []);

  return {
    isConnected, isConnecting, error, isMuted, isSpeaking, isAgentSpeaking,
    postVoiceStatus, connect, disconnect, toggleMicrophone,
  };
}
