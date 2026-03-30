"use client";

import React, { useState, useEffect } from "react";
import { Play, Mic, MicOff, PhoneOff, Loader2 } from "lucide-react";
import { useLiveKit } from "../../hooks/useLiveKit";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../ui/Toast";
import { debugError } from "../../lib/debugLog";
import AudioVisualizer from "./AudioVisualizer";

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
  } = useLiveKit();
  const { session, loading: authLoading } = useAuth();
  const toast = useToast();
  const [roomName, setRoomName] = useState<string>(
    () => `${crypto.randomUUID()}`,
  );
  const [progress, setProgress] = useState(0);
  const [voiceConsent, setVoiceConsent] = useState(false);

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
          className="rounded-full font-medium inline-flex items-center justify-center gap-2 transition-opacity hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed w-20 h-20 flex-shrink-0"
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
    <div className="w-full max-w-2xl mx-auto px-4 py-12 animate-fade-in" style={themeBg}>
      <div className="flex flex-col items-center space-y-12">
        
        {/* Connection Status Badge */}
        <div className="flex flex-col items-center gap-3">
          <div className="flex items-center gap-2.5 px-4 py-1.5 rounded-full border bg-white/50 backdrop-blur-md shadow-sm" 
               style={{ borderColor: "var(--color-border-light)" }}>
            <div className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-red-500"></span>
            </div>
            <span className="text-[11px] font-bold uppercase tracking-[0.15em] text-red-500" style={{ fontFamily: 'var(--font-family-card)' }}>
              Live • Connected to Akira
            </span>
          </div>
          <p className="text-xs text-[var(--color-text-muted)] animate-pulse">Assistant is listening...</p>
        </div>
        {/* Updated Siri-style Orb */}
        <div className="relative flex items-center justify-center py-10">
          <div className="relative w-36 h-36 rounded-full overflow-hidden 
            bg-black/20 backdrop-blur-xl 
            shadow-[0_0_80px_rgba(0,150,255,0.25)] 
            ring-1 ring-white/20 
            group cursor-pointer transition-all duration-700 hover:scale-105">

            {/* Gradient Base Glow */}
            <div className="absolute inset-0 z-0">
              <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_30%,rgba(0,180,255,0.6),transparent_60%)] animate-siri-float-1 blur-2xl" />
              <div className="absolute inset-0 bg-[radial-gradient(circle_at_70%_70%,rgba(180,0,255,0.5),transparent_60%)] animate-siri-float-2 blur-2xl" />
              <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_20%,rgba(255,0,150,0.4),transparent_60%)] animate-siri-float-3 blur-2xl" />
            </div>

            {/* Inner Glass Layer */}
            <div className="absolute inset-[6px] rounded-full bg-black/30 backdrop-blur-md z-10" />

            {/* Core Glow */}
            <div className="absolute inset-0 flex items-center justify-center z-20">
              <div className="w-20 h-20 rounded-full 
                bg-gradient-to-br from-blue-400 via-purple-500 to-pink-500 
                blur-2xl opacity-70 animate-pulse" />
            </div>

            {/* Voice Feedback */}
            <div className="absolute inset-0 flex items-center justify-center z-30">
              <div className="relative flex items-center justify-center">
                <div className="z-40 transition-all duration-500">
                  {isMuted ? (
                    <MicOff className="w-10 h-10 text-white/70" strokeWidth={1.5} />
                  ) : (
                    <div className="flex gap-[3px] items-end h-8">
                      {[1, 2, 3, 4, 3, 2, 1].map((h, i) => (
                        <div
                          key={i}
                          className="w-[3px] rounded-full animate-voice-wave 
                            bg-gradient-to-t from-blue-300 via-purple-400 to-pink-400"
                          style={{
                            height: `${h * 6}px`,
                            animationDelay: `${i * 0.1}s`,
                            boxShadow: "0 0 12px rgba(120,120,255,0.8)"
                          }}
                        />
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
          
          {/* Atmospheric Background Glow */}
          <div className="absolute inset-x-0 inset-y-0 bg-gradient-to-tr from-purple-500/5 via-blue-500/5 to-cyan-500/5 blur-3xl rounded-full scale-150 -z-10 animate-pulse" />
        </div>

        {/* Audio Visualizer Integration */}
        <div className="w-full max-w-md bg-[var(--color-card)]/40 p-6 rounded-[32px] border border-[var(--color-border-light)] backdrop-blur-sm shadow-xl">
          <AudioVisualizer room={room} isConnected={isConnected} />
        </div>

        {/* Controls - Modern Glassmorphic Design */}
        <div className="flex items-center gap-6">
          <button
            onClick={toggleMicrophone}
            className={`group w-16 h-16 rounded-full flex items-center justify-center transition-all duration-300 shadow-lg border ${
              isMuted
                ? "bg-red-500 border-red-400 text-white hover:bg-red-600 scale-95"
                : "bg-white/80 border-[var(--color-border)] text-[var(--color-text-primary)] hover:bg-white hover:shadow-xl hover:scale-105"
            }`}
            title={isMuted ? "Unmute" : "Mute"}
          >
            {isMuted ? (
              <MicOff className="w-7 h-7" />
            ) : (
              <Mic className="w-7 h-7 group-hover:text-[var(--color-accent)]" />
            )}
          </button>
          
          <button
            onClick={handleEndCall}
            className="h-16 px-8 rounded-full font-bold flex items-center gap-3 bg-red-500 text-white shadow-lg hover:bg-red-600 hover:shadow-red-500/20 hover:scale-105 transition-all duration-300 border border-red-400/50"
            title="End Call"
          >
            <PhoneOff className="w-6 h-6" />
            <span className="uppercase tracking-widest text-xs cursor-pointer">End Call</span>
          </button>
        </div>

        {/* Guidance Text */}
        <div className="text-center space-y-2 max-w-sm px-6">
          <p className="text-[13px] font-medium leading-relaxed" style={themeText}>
            Speak naturally. Akira is listening to your career goals.
          </p>
          <p className="text-[11px] tracking-tight" style={themeTextMuted}>
            Conversation is encrypted and saved automatically to your profile.
          </p>
        </div>

        {error && (
          <div className="w-full max-w-md px-4 py-3 rounded-2xl border text-center animate-shake" 
               style={{ borderColor: "var(--color-error)", color: "var(--color-error)", backgroundColor: "var(--color-error-light)" }}>
            <p className="text-xs font-semibold">{error}</p>
          </div>
        )}
      </div>
    </div>
  );
};
