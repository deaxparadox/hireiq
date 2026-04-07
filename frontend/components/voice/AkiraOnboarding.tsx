"use client";

import React, { useState, useEffect } from "react";
import { Play, Mic, MicOff, PhoneOff, Loader2 } from "lucide-react";
import { useLiveKit } from "../../hooks/useLiveKit";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../ui/Toast";
import { debugError } from "../../lib/debugLog";
import AudioVisualizer from "./AudioVisualizer";
import { FluidOrb } from "./FluidOrb";

interface AkiraOnboardingProps {
  onClose?: () => void;
}

/** Generate unique room name per session */
function generateUniqueRoomName(): string {
  const prefix = "voice";
  return `${prefix}-${Date.now()}-${Math.random().toString(36).substring(7)}`;
}

export const AkiraOnboarding: React.FC<AkiraOnboardingProps> = ({
  onClose,
}) => {
  const {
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
  } = useLiveKit();
  const { session, loading: authLoading } = useAuth();
  const toast = useToast();
  const [roomName, setRoomName] = useState<string>(
    () => `${crypto.randomUUID()}`,
  );
  const [progress, setProgress] = useState(0);
  const [voiceConsent, setVoiceConsent] = useState(false);
  const [audioLevels, setAudioLevels] = useState({ micLevel: 0, remoteLevel: 0 });
  const [wasConnected, setWasConnected] = useState(false);

  // Bug 2: Detect server-side disconnect (after goodbye) and trigger onClose → navigate to matches
  useEffect(() => {
    if (isConnected) {
      setWasConnected(true);
    } else if (wasConnected && !isConnected) {
      // Room was connected and now isn't — server disconnected after saving profile
      if (onClose) onClose();
    }
  }, [isConnected, wasConnected, onClose]);

  // Ensure we have a room name once session is available
  useEffect(() => {
    if (session?.user?.email && roomName === "") {
      const timestamp = Date.now();
      const userEmail = session.user.email.split("@")[0];
      setRoomName(`voice-${userEmail}-${timestamp}`);
    }
  }, [session]);

  const CONNECTION_TIMEOUT_MS = 15000;

  // Handle play button click - starts voice call (only enabled when session is ready)
  const handlePlayClick = async () => {
    if (isConnecting || isConnected) return;
    if (!session?.access_token) {
      toast.error("Sign in required", "Please sign in to start a voice call.");
      return;
    }
    if (!voiceConsent) {
      toast.error("Consent required", "Please confirm voice processing below before starting.");
      return;
    }

    const uniqueRoom = generateUniqueRoomName();
    setRoomName(uniqueRoom);

    let timeoutId: ReturnType<typeof setTimeout> | null = null;
    const timeoutPromise = new Promise<never>((_, reject) => {
      timeoutId = setTimeout(
        () => reject(new Error("Connection timed out after 15 seconds. Please try again.")),
        CONNECTION_TIMEOUT_MS
      );
    });

    try {
      await Promise.race([connect(uniqueRoom), timeoutPromise]);
      if (timeoutId) clearTimeout(timeoutId);
      toast.success("Connected", "Voice call started");
    } catch (err: unknown) {
      if (timeoutId) clearTimeout(timeoutId);
      const message =
        err instanceof Error ? err.message : "Failed to start voice call";
      debugError("Voice call failed:", err);
      toast.error("Connection Failed", message);
    }
  };

  const handleEndCall = async () => {
    try {
      await disconnect();
      setProgress(0);
      toast.success("Call Ended", "Voice call disconnected");
      if (onClose) {
        onClose();
      }
    } catch (err: any) {
      toast.error("Error", "Failed to end call");
    }
  };

  // Show error toast when error occurs (only for real errors, not initial load)
  useEffect(() => {
    if (error && !authLoading) {
      toast.error("Voice Call Error", error);
    }
  }, [error, authLoading, toast]);

  // Shared single-page theme wrapper (matches landing)
  const themeBg = { backgroundColor: "var(--color-background)" };
  const themeText = { color: "var(--landing-text)" };
  const themeTextMuted = { color: "var(--landing-text-muted)" };

  // Wait for auth to be resolved before showing voice UI (avoids "Please sign in" flash when user is actually signed in)
  if (authLoading) {
    return (
      <div className="w-full min-h-[280px] flex flex-col items-center justify-center px-4 py-12" style={themeBg}>
        <Loader2 className="w-10 h-10 animate-spin" style={themeTextMuted} />
        <p className="mt-4 text-sm" style={themeTextMuted}>Checking sign-in...</p>
      </div>
    );
  }

  // Voice unavailable when LiveKit URL is not configured (e.g. missing NEXT_PUBLIC_LIVEKIT_URL)
  if (!process.env.NEXT_PUBLIC_LIVEKIT_URL?.trim()) {
    return (
      <div className="w-full min-h-[280px] flex flex-col items-center justify-center px-4 py-12 text-center" style={themeBg}>
        <p className="font-medium" style={themeText}>Voice unavailable</p>
        <p className="mt-2 text-sm max-w-sm" style={themeTextMuted}>
          Set NEXT_PUBLIC_LIVEKIT_URL in the frontend environment to enable the voice agent.
        </p>
      </div>
    );
  }

  if (!session?.user?.id) {
    return (
      <div className="w-full min-h-[280px] flex flex-col items-center justify-center px-4 py-12 text-center" style={themeBg}>
        <p className="mb-2" style={themeText}>Please sign in to start a voice call with Akira.</p>
        <p className="text-sm" style={themeTextMuted}>Use the account menu to sign in.</p>
      </div>
    );
  }

  // Connecting state
  if (isConnecting) {
    return (
      <div className="w-full min-h-[280px] flex flex-col items-center justify-center px-4 py-12" style={themeBg}>
        <Loader2 className="w-12 h-12 animate-spin" style={themeText} />
        <p className="mt-4 text-xl font-semibold" style={themeText}>Connecting...</p>
        <p className="mt-1 text-sm" style={themeTextMuted}>Setting up your call with Akira</p>
      </div>
    );
  }

  // Not connected — simple quote + single voice bot button (single-page theme)
  if (!isConnected) {
    return (
      <div className="w-full min-h-[320px] flex flex-col items-center justify-center px-4 py-12" style={themeBg}>
        {/* Quote above */}
        <p
          className="text-center max-w-lg mb-6 text-lg md:text-xl leading-relaxed"
          style={{ ...themeTextMuted, fontFamily: "var(--font-family-serif)" }}
        >
          &ldquo;Tell me what you want — I&rsquo;ll match you with the right companies and roles.&rdquo;
        </p>

        <label className="flex items-start gap-3 max-w-md mb-8 text-left text-sm cursor-pointer" style={themeTextMuted}>
          <input
            type="checkbox"
            checked={voiceConsent}
            onChange={(e) => setVoiceConsent(e.target.checked)}
            className="mt-1 h-4 w-4 shrink-0 rounded border-gray-400"
            aria-label="Consent to voice and transcript processing"
          />
          <span>
            I agree that my voice and conversation may be processed by our AI providers (e.g. speech and language
            models) to run this call and improve the service, as described in the privacy policy.
          </span>
        </label>

        {/* Single centered voice bot button */}
        <button
          onClick={handlePlayClick}
          disabled={isConnecting || !voiceConsent}
          className="rounded-full cursor-pointer font-medium inline-flex items-center justify-center gap-2 transition-opacity hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed w-20 h-20 flex-shrink-0"
          style={{
            backgroundColor: "var(--landing-cta-bg)",
            color: "var(--landing-cta-text)",
          }}
          aria-label="Start voice onboarding"
        >
          {isConnecting ? (
            <Loader2 className="w-8 h-8 animate-spin" />
          ) : (
            <Play className="w-8 h-8 ml-0.5" fill="currentColor" />
          )}
        </button>
        <p className="mt-4 text-sm" style={themeTextMuted}>Start voice call with Akira</p>

        {error && (
          <div className="mt-6 px-4 py-3 rounded-xl border text-center max-w-md" style={{ borderColor: "var(--color-error)", color: "var(--color-error)", backgroundColor: "var(--color-error-light)" }}>
            <p className="text-sm">{error}</p>
          </div>
        )}
      </div>
    );
  }

  // Connected - Active call screen (Premium AI interface)
  return (
    <div
      className="w-full max-w-2xl mx-auto px-4 py-8 md:py-10 animate-fade-in"
      style={themeBg}
    >
      <div className="rounded-[32px] backdrop-blur-md overflow-hidden" style={{ borderColor: "var(--color-border-light)" }}>
        <div className="flex flex-col items-center gap-7 md:gap-9 p-6 md:p-8">
          {/* Connection Status Badge */}
          <div className="flex flex-col items-center gap-2">
            <div
              className="flex items-center gap-2.5 px-4 py-1.5 rounded-full border bg-white/50 backdrop-blur-md shadow-sm"
              style={{ borderColor: "var(--color-border-light)" }}
            >
              <div className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-red-500"></span>
              </div>
              <span
                className="text-[11px] font-bold uppercase tracking-[0.15em] text-red-500"
                style={{ fontFamily: "var(--font-family-card)" }}
              >
                Live • Connected to Akira
              </span>
            </div>
            <p className="text-xs text-[var(--color-text-muted)] animate-pulse">
              Assistant is listening...
            </p>
          </div>

          {/* Next-Gen Fluid AI Orb */}
          <div className="relative flex items-center justify-center py-4">
            <FluidOrb
              isSpeaking={isSpeaking}
              isAgentSpeaking={isAgentSpeaking}
              audioLevel={isAgentSpeaking ? audioLevels.remoteLevel : audioLevels.micLevel}
            />
          </div>

          {/* Audio Visualizer Integration - Refined Glassmorphic Design */}
          <div className="w-full max-w-md bg-white/40 backdrop-blur-xl px-5 py-4 rounded-[28px] border border-white/50 shadow-[0_8px_32px_rgba(0,0,0,0.04)]">
            <AudioVisualizer
              room={room}
              isConnected={isConnected}
              onLevelsChange={setAudioLevels}
            />
          </div>

          {/* Controls - Modern Glassmorphic Design */}
          <div className="flex items-center gap-5 md:gap-7">
            {/* Mic Toggle */}
            <button
              onClick={toggleMicrophone}
              className={`group relative w-10 h-10 cursor-pointer md:w-12 md:h-12 rounded-full flex items-center justify-center 
    transition-all duration-300 ease-out shadow-md border backdrop-blur-md
    focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-400
    ${isMuted
                  ? "bg-red-500/90 border-red-400 text-white hover:bg-red-600 active:scale-90"
                  : "bg-white/70 border-gray-300 text-gray-800 hover:bg-white hover:shadow-xl hover:scale-110 active:scale-95"
                }`}
              title={isMuted ? "Unmute microphone" : "Mute microphone"}
            >
              {/* Glow effect */}
              <span className="absolute inset-0 rounded-full opacity-0 group-hover:opacity-100 transition duration-300 bg-gradient-to-tr from-white/20 to-transparent"></span>

              {isMuted ? (
                <MicOff className="w-5 h-5 md:w-6 md:h-6 transition-transform duration-300 group-hover:rotate-6" />
              ) : (
                <Mic className="w-5 h-5 md:w-6 md:h-6 transition-all duration-300 group-hover:text-indigo-500 group-hover:scale-110" />
              )}
            </button>

            {/* End Call Button */}
            <button
              onClick={handleEndCall}
              className="group relative h-11 md:h-12 px-6 md:px-8 cursor-pointer rounded-full font-semibold flex items-center gap-3
    bg-gradient-to-r from-red-500 to-red-600 text-white
    shadow-lg hover:shadow-red-500/30 hover:scale-105 active:scale-95
    transition-all duration-300 border border-red-400/50
    focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
              title="End Call"
            >
              {/* Subtle glow */}
              <span className="absolute inset-0 rounded-full opacity-0 group-hover:opacity-100 transition duration-300 bg-white/10"></span>

              <PhoneOff className="w-5 h-5 md:w-6 md:h-6 transition-transform duration-300 group-hover:-rotate-12" />

              <span className="uppercase tracking-wider text-xs md:text-sm">
                End Call
              </span>
            </button>
          </div>

          {/* Guidance Text */}
          <div className="text-center space-y-2 max-w-sm px-2">
            <p className="text-[13px] font-medium leading-relaxed" style={themeText}>
              Speak naturally. Akira is listening to your career goals.
            </p>
            <p className="text-[11px] tracking-tight" style={themeTextMuted}>
              Conversation is encrypted and saved automatically to your profile.
            </p>
          </div>

          {error && (
            <div
              className="w-full max-w-md px-4 py-3 rounded-2xl border text-center animate-shake"
              style={{
                borderColor: "var(--color-error)",
                color: "var(--color-error)",
                backgroundColor: "var(--color-error-light)",
              }}
            >
              <p className="text-xs font-semibold">{error}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
