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
        <h3 className="mt-4 text-xl font-semibold" style={themeText}>Connecting...</h3>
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
          className="text-center max-w-lg mb-10 text-lg md:text-xl leading-relaxed"
          style={{ ...themeTextMuted, fontFamily: "var(--font-family-serif)" }}
        >
          &ldquo;Tell me what you want — I&rsquo;ll match you with the right companies and roles.&rdquo;
        </p>

        {/* Single centered voice bot button */}
        <button
          onClick={handlePlayClick}
          disabled={isConnecting}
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

  // Connected - Active call screen (same theme; keep layout for data/controls)
  return (
    <div className="w-full max-w-2xl mx-auto px-4 py-8" style={themeBg}>
      <div className="flex flex-col items-center space-y-8">
        {/* Status indicator */}
        <div className="flex items-center gap-2 px-4 py-2 rounded-full border" style={{ backgroundColor: "var(--color-success-light)", borderColor: "var(--color-success)", color: "var(--color-success)" }}>
          <div className="w-2 h-2 rounded-full bg-current animate-pulse" />
          <span className="text-sm font-medium">Connected to Akira</span>
        </div>

        {/* Main voice visual */}
        <div className="relative">
          <div
            className="w-32 h-32 rounded-full flex items-center justify-center shadow-lg"
            style={{ backgroundColor: "var(--landing-cta-bg)", color: "var(--landing-cta-text)" }}
          >
            <span className="text-5xl" aria-hidden>🎙️</span>
          </div>
        </div>

        {/* Audio Visualizer - unchanged for data */}
        <div className="w-full max-w-md">
          <AudioVisualizer room={room} isConnected={isConnected} />
        </div>

        {/* Control buttons - theme-aligned */}
        <div className="flex items-center gap-4">
          <button
            onClick={toggleMicrophone}
            className={`p-4 rounded-2xl font-semibold shadow-md transition-all border ${
              isMuted
                ? "border-red-500 text-white"
                : "border border-[var(--color-border)] bg-[var(--color-card)]"
            }`}
            style={isMuted ? { backgroundColor: "var(--color-error)" } : themeText}
            title={isMuted ? "Unmute" : "Mute"}
          >
            {isMuted ? <MicOff className="w-6 h-6" /> : <Mic className="w-6 h-6" />}
          </button>
          <button
            onClick={handleEndCall}
            className="px-6 py-3 rounded-full font-medium inline-flex items-center gap-2 border-0 transition-opacity hover:opacity-90"
            style={{ backgroundColor: "var(--color-error)", color: "var(--color-text-inverse)" }}
            title="End Call"
          >
            <PhoneOff className="w-5 h-5" />
            <span>End Call</span>
          </button>
        </div>

        <p className="text-sm text-center max-w-md" style={themeTextMuted}>
          Speak naturally and Akira will guide you through completing your profile. The conversation will be saved automatically.
        </p>

        {error && (
          <div className="w-full px-4 py-3 rounded-xl border text-center" style={{ borderColor: "var(--color-error)", color: "var(--color-error)", backgroundColor: "var(--color-error-light)" }}>
            <p className="text-sm">{error}</p>
          </div>
        )}
      </div>
    </div>
  );
};
