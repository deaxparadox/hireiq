"use client";

import { useState, useEffect, useCallback, useRef } from 'react';
import { getLiveKitToken, triggerPostVoiceTasks } from '../lib/livekitApi';
import { apiClient } from '../lib/apiClient';
import { useAuth } from './useAuth';
import { useToast } from '../components/ui/Toast';
import { debugLog, debugError } from '../lib/debugLog';

import type { Room, RoomEvent, RemoteParticipant } from 'livekit-client';

export type PostVoiceStatus = 'idle' | 'updating' | 'done' | 'timeout';

export interface UseLiveKitReturn {
  room: Room | null;
  isConnected: boolean;
  isConnecting: boolean;
  error: string | null;
  connect: (roomName: string) => Promise<void>;
  disconnect: () => Promise<void>;
  toggleMicrophone: () => void;
  isMuted: boolean;
  isSpeaking: boolean;
  isAgentSpeaking: boolean;
  postVoiceStatus: PostVoiceStatus;
}

const POLL_INTERVAL_MS = 5_000;
const POLL_TIMEOUT_MS = 60_000;

export const useLiveKit = (): UseLiveKitReturn => {
  const [room, setRoom] = useState<Room | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isMuted, setIsMuted] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isAgentSpeaking, setIsAgentSpeaking] = useState(false);
  const [postVoiceStatus, setPostVoiceStatusState] = useState<PostVoiceStatus>('idle');
  const { session } = useAuth();
  const toast = useToast();

  // Ref so timeout/interval closures read current value without stale closure
  const postVoiceStatusRef = useRef<PostVoiceStatus>('idle');
  const pollIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const pollTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const setPostVoiceStatus = (s: PostVoiceStatus) => {
    postVoiceStatusRef.current = s;
    setPostVoiceStatusState(s);
  };

  const clearPolling = () => {
    if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    if (pollTimeoutRef.current) clearTimeout(pollTimeoutRef.current);
    pollIntervalRef.current = null;
    pollTimeoutRef.current = null;
  };

  const startPostVoicePolling = (sessionEndTime: number) => {
    setPostVoiceStatus('updating');

    pollIntervalRef.current = setInterval(async () => {
      try {
        const res = await apiClient<{ profile?: { updated_at?: string } }>('/user/profile');
        const updatedAt = res?.profile?.updated_at
          ? new Date(res.profile.updated_at).getTime()
          : 0;
        if (updatedAt > sessionEndTime) {
          clearPolling();
          setPostVoiceStatus('done');
          setTimeout(() => setPostVoiceStatus('idle'), 3_000);
        }
      } catch {
        // polling is best-effort — ignore fetch errors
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

  // Bug fix: prevent duplicate concurrent connect() calls. State updates are
  // async, so two rapid clicks (or React strict mode in dev) could both pass
  // the `if (isConnecting || isConnected) return` check before either updates
  // state. A ref is checked synchronously and dedupes the second call.
  const inflightConnectRef = useRef<Promise<void> | null>(null);
  const activeRoomRef = useRef<Room | null>(null);

  const connect = useCallback(
    async (roomName: string) => {
      // Idempotency: if a connection is already in flight or established,
      // return the in-flight promise (or no-op if already connected) instead
      // of creating a second LiveKit room.
      if (inflightConnectRef.current) {
        debugLog('useLiveKit.connect: in-flight connect already pending, returning existing promise');
        return inflightConnectRef.current;
      }
      if (activeRoomRef.current) {
        debugLog('useLiveKit.connect: room already active, no-op');
        return;
      }

      setIsConnecting(true);
      setError(null);

      const connectPromise = (async () => {
      try {
        if (!session?.user?.id || !session?.access_token) {
          const err = 'Please sign in to start a voice call.';
          setError(err);
          throw new Error(err);
        }
        // Get token from backend (backend requires auth and uses authenticated user_id as identity)
        const tokenData = await getLiveKitToken(
          session.user.id,
          roomName,
          session.access_token
        );
        if (!tokenData?.token) throw new Error('Failed to get voice call token. Please sign in and try again.');

        // Get LiveKit URL from environment
        const livekitUrl = process.env.NEXT_PUBLIC_LIVEKIT_URL;
        if (!livekitUrl) {
          const err = 'LIVEKIT_URL not configured in environment';
          setError(err);
          throw new Error(err);
        }

        // Dynamically import LiveKit client (only when needed)
        const { Room, RoomEvent } = await import('livekit-client');

        // Create and connect to room
        const newRoom = new Room({
          // Configure room options
          adaptiveStream: true,
          dynacast: true,
        });

        // Connect to LiveKit server
        await newRoom.connect(livekitUrl, tokenData.token);

        // Set up event listeners
        newRoom.on(RoomEvent.ParticipantConnected, () => {
          debugLog('Participant connected');
          newRoom.localParticipant.setMicrophoneEnabled(true);
          setIsMuted(false);
        });

        newRoom.on(RoomEvent.ParticipantDisconnected, () => {
          debugLog('Participant disconnected');
        });

        newRoom.on(RoomEvent.Disconnected, () => {
          debugLog('Room disconnected');
          setIsConnected(false);
          setRoom(null);
          activeRoomRef.current = null;

          const sessionEndTime = Date.now();
          void triggerPostVoiceTasks();
          startPostVoicePolling(sessionEndTime);
        });

        newRoom.on(RoomEvent.Reconnecting, () => {
          debugLog('Reconnecting to room...');
        });

        newRoom.on(RoomEvent.Reconnected, () => {
          debugLog('Reconnected to room');
        });

        newRoom.on(RoomEvent.ActiveSpeakersChanged, (speakers) => {
          const localSpeaking = speakers.some(p => p.isLocal);
          const remoteSpeaking = speakers.some(p => !p.isLocal);
          setIsSpeaking(localSpeaking);
          setIsAgentSpeaking(remoteSpeaking);
        });

        // Enable microphone by default
        await newRoom.localParticipant.setMicrophoneEnabled(true);
        setIsMuted(false);

        // Track the active room synchronously via ref so a second connect()
        // call can detect it before React state updates land.
        activeRoomRef.current = newRoom;
        setRoom(newRoom);
        setIsConnected(true);
        setError(null);
      } catch (err: unknown) {
        debugError('Failed to connect to LiveKit:', err);
        setError(err instanceof Error ? err.message : 'Failed to connect to voice call');
        setIsConnected(false);
        setRoom(null);
        activeRoomRef.current = null;
        throw err;
      } finally {
        setIsConnecting(false);
        // Clear the in-flight ref AFTER state updates so the next connect
        // call sees the new state (or fresh slate on error).
        inflightConnectRef.current = null;
      }
      })();

      inflightConnectRef.current = connectPromise;
      return connectPromise;
    },
    [session]
  );

  const disconnect = useCallback(async () => {
    if (room) {
      try {
        room.disconnect();
        setRoom(null);
        activeRoomRef.current = null;
        setIsConnected(false);
        setIsMuted(false);
        setError(null);
      } catch (err) {
        debugError('Error disconnecting from room:', err);
        setError('Failed to disconnect');
      }
    }
  }, [room]);

  const toggleMicrophone = useCallback(async () => {
    if (room) {
      try {
        const nextMuted = !isMuted;
        await room.localParticipant.setMicrophoneEnabled(!nextMuted);
        setIsMuted(nextMuted);
      } catch (err) {
        debugError('Error toggling microphone:', err);
        setError('Failed to toggle microphone');
      }
    }
  }, [room, isMuted]);

  // Cleanup on unmount: disconnect room and clear polling
  useEffect(() => {
    return () => {
      clearPolling();
      if (room) {
        try {
          room.disconnect();
        } catch (err) {
          debugError("Cleanup: room.disconnect failed", err);
        }
      }
    };
  }, [room]);

  return {
    room,
    isConnected,
    isConnecting,
    error,
    connect,
    disconnect,
    toggleMicrophone,
    isMuted,
    isSpeaking,
    isAgentSpeaking,
    postVoiceStatus,
  };
};
