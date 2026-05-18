"use client";

import Link from "next/link";
import React, { useState, useEffect } from "react";
import { Play, Mic, MicOff, PhoneOff, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useLiveKit } from "../../hooks/useLiveKit";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../ui/Toast";
import { debugError } from "../../lib/debugLog";
import AudioVisualizer from "./AudioVisualizer";
import { FluidOrb } from "./FluidOrb";
import ErrorAlert from "../custom-ui/ErrorAlert";

interface AkiraOnboardingProps {
  onClose?: () => void;
  isCompact?: boolean;
  voiceConsent?: boolean;
  onVoiceConsentChange?: (v: boolean) => void;
  // Accessibility / UX fix (#42): when provided, the start screen renders a
  // "Prefer to type?" link that lets users opt out of voice and complete
  // their profile via the text form. Optional so the existing call sites
  // (chat overlay, AkiraOverlay) keep their voice-only flow untouched.
  onSkip?: () => void;
}

/** Generate unique room name per session */
function generateUniqueRoomName(): string {
  const prefix = "voice";
  return `${prefix}-${Date.now()}-${Math.random().toString(36).substring(7)}`;
}

export const AkiraOnboarding: React.FC<AkiraOnboardingProps> = ({
  onClose,
  isCompact = false,
  voiceConsent: voiceConsentProp,
  onVoiceConsentChange,
  onSkip,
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
  const [voiceConsentLocal, setVoiceConsentLocal] = useState(false);
  const voiceConsent = typeof voiceConsentProp === 'boolean' ? voiceConsentProp : voiceConsentLocal;
  const setVoiceConsent = (v: boolean) => {
    if (onVoiceConsentChange) onVoiceConsentChange(v);
    else setVoiceConsentLocal(v);
  };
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
    } catch (err: unknown) {
      toast.error("Error", "Failed to end call");
    }
  };

  // Show error toast when error occurs (only for real errors, not initial load)
  useEffect(() => {
    if (error && !authLoading) {
      toast.error("Voice Call Error", error);
    }
  }, [error, authLoading, toast]);

  // Shared single-page theme classes (matches landing)
  const themeBgClass = "";
  const themeTextClass = "text-landing-text";
  const themeTextMutedClass = "text-landing-text-muted";

  // Wait for auth to be resolved before showing voice UI (avoids "Please sign in" flash when user is actually signed in)
  if (authLoading) {
    return (
      <div className={`w-full ${isCompact ? 'min-h-[150px]' : 'min-h-[280px]'} flex flex-col items-center justify-center px-4 py-12 ${themeBgClass}`}>
        <Loader2 className={`w-10 h-10 animate-spin ${themeTextMutedClass}`} />
        <p className={`mt-4 text-sm ${themeTextMutedClass}`}>Checking sign-in...</p>
      </div>
    );
  }

  // Voice unavailable when LiveKit URL is not configured
  if (!process.env.NEXT_PUBLIC_LIVEKIT_URL?.trim()) {
    return (
      <div className={`w-full ${isCompact ? 'min-h-[150px]' : 'min-h-[280px]'} flex flex-col items-center justify-center px-4 py-8 text-center ${themeBgClass}`}>
        <p className={`font-medium ${themeTextClass}`}>Voice unavailable</p>
        <p className={`mt-2 text-sm max-w-sm ${themeTextMutedClass}`}>
          Voice agent integration is not configured.
        </p>
      </div>
    );
  }

  if (!session?.user?.id) {
    return (
      <div className={`w-full ${isCompact ? 'min-h-[150px]' : 'min-h-[280px]'} flex flex-col items-center justify-center px-4 py-12 text-center ${themeBgClass}`}>
        <p className={`mb-2 ${themeTextClass}`}>Please sign in to start a voice call.</p>
      </div>
    );
  }

  // Connecting state
  if (isConnecting) {
    return (
      <div className={`w-full ${isCompact ? 'min-h-[150px]' : 'min-h-[280px]'} flex flex-col items-center justify-center px-4 py-12 ${themeBgClass}`}>
        <Loader2 className={`w-12 h-12 animate-spin ${themeTextClass}`} />
        <p className={`mt-4 text-xl font-semibold ${themeTextClass}`}>Connecting...</p>
      </div>
    );
  }

  // Not connected — simple quote + single voice bot button (single-page theme)
  if (!isConnected) {
    return (
      <div className={`w-full ${isCompact ? 'min-h-[160px] py-4' : 'min-h-[320px] py-12'} flex flex-col items-center justify-center px-4 ${themeBgClass}`}>
        {/* Quote above */}
        {!isCompact && (
          <p
            className={`text-center max-w-lg mb-6 text-lg md:text-xl leading-relaxed ${themeTextMutedClass} font-serif`}
          >
            &ldquo;Tell me what you want — I&rsquo;ll match you with the right companies and roles.&rdquo;
          </p>
        )}

        {/* GDPR Art 7(1): consent must be explicit, but we only need to
            collect it once per browser. AkiraContext mirrors it to
            localStorage, so a returning user who already consented never
            sees this checkbox again. */}
        {!voiceConsent && (
          <div className={`max-w-md ${isCompact ? 'mb-4' : 'mb-8'}`}>
            <p className={`text-[12px] leading-relaxed ${themeTextMutedClass} mb-3 p-3 rounded-md bg-muted/40`}>
              During this conversation, Akira will create a text transcript of what you say.
              After the session, the transcript is analysed by AI to generate a profile assessment
              across 8 professional dimensions (e.g. technical depth, communication clarity, domain expertise).
              These scores help personalise your company recommendations. You can view your scores
              at any time in your profile settings.
            </p>
            <label className={`flex items-start gap-3 text-left text-sm cursor-pointer ${themeTextMutedClass}`}>
              <input
                type="checkbox"
                checked={voiceConsent}
                onChange={(e) => setVoiceConsent(e.target.checked)}
                className="mt-1 h-4 w-4 shrink-0 rounded border-border"
                aria-label="Consent to voice and transcript processing"
              />
              <span className={isCompact ? 'text-[11px] leading-tight' : ''}>
                I agree that my voice and conversation may be processed by our AI providers (e.g. speech and language
                models) to run this call and improve the service, as described in the{" "}
                <Link href="/privacy" className="underline underline-offset-4 hover:opacity-80">
                  Privacy Policy
                </Link>
                {" "}and{" "}
                <Link href="/terms" className="underline underline-offset-4 hover:opacity-80">
                  Terms of Service
                </Link>.
              </span>
            </label>
          </div>
        )}

        {/* Single centered voice bot button */}
        <Button
          onClick={handlePlayClick}
          disabled={isConnecting || !voiceConsent}
          className={`rounded-full cursor-pointer font-medium inline-flex items-center justify-center gap-2 transition-opacity hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed ${isCompact ? 'w-16 h-16' : 'w-20 h-20'} flex-shrink-0 bg-landing-cta-bg text-landing-cta-text [&_svg]:size-auto`}
          aria-label="Start voice onboarding"
        >
          {isConnecting ? (
            <Loader2 className={`${isCompact ? 'w-6 h-6' : 'w-8 h-8'} animate-spin`} />
          ) : (
            <Play className={`${isCompact ? 'w-6 h-6' : 'w-8 h-8'} ml-0.5`} fill="currentColor" />
          )}
        </Button>
        {!isCompact && <p className={`mt-4 text-sm ${themeTextMutedClass}`}>Start voice call with Akira</p>}

        {/* Accessibility / UX fix (#42): voice-free escape hatch. Rendered
            only when the parent supplies onSkip — keeps existing voice-only
            surfaces (chat overlay, AkiraOverlay) unchanged. */}
        {onSkip && (
          <button
            type="button"
            onClick={onSkip}
            className={`mt-3 ${isCompact ? 'text-[12px]' : 'text-sm'} font-medium underline underline-offset-4 hover:opacity-80 ${themeTextMutedClass}`}
          >
            Prefer to type? Fill the form instead
          </button>
        )}

        {error && (
          <ErrorAlert message={error} className="mt-6 max-w-md text-center" />
        )}
      </div>
    );
  }

  // Connected - Active call screen (Premium AI interface)
  return (
    <div
      className={`w-full max-w-2xl mx-auto ${isCompact ? 'px-2 py-0' : 'px-4 py-2 md:py-2'} animate-fade-in`}
    >
      <div className={`${isCompact ? 'rounded-[24px]' : 'rounded-[32px]'} backdrop-blur-md overflow-hidden ${isCompact ? 'border-transparent' : ''}`}>
        <div className={`flex flex-col items-center ${isCompact ? 'gap-3 p-3' : 'gap-7 md:gap-9 p-6 md:p-8'}`}>
          {/* Connection Status Badge */}
          {!isCompact && (
            <div className="flex flex-col items-center gap-2">
              <div
                className="flex items-center gap-2.5 px-4 py-1.5 rounded-full border bg-card/50 backdrop-blur-md shadow-sm border-border-light"
              >
                <div className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-red-500"></span>
                </div>
                <span
                  className="text-[11px] font-bold uppercase tracking-[0.15em] text-red-500 font-card"
                >
                  Live • Connected to Akira
                </span>
              </div>
              <p className="text-xs text-muted-foreground animate-pulse">
                Assistant is listening...
              </p>
            </div>
          )}

          {/* Next-Gen Fluid AI Orb — same wrapper sizing as
              AkiraFloatingVoiceButton's connected-state (h-32 w-32 scale-75)
              when compact, so the chat-page overlay matches the right-bottom
              floating widget visually. */}
          <div
            className={`relative flex items-center justify-center ${
              isCompact ? 'h-32 w-32 scale-75' : 'py-4'
            }`}
          >
            <FluidOrb
              isSpeaking={isSpeaking}
              isAgentSpeaking={isAgentSpeaking}
              audioLevel={isAgentSpeaking ? audioLevels.remoteLevel : audioLevels.micLevel}
            />
          </div>

          {/* Audio Visualizer — must always mount so it attaches remote audio
              tracks to <audio> elements; otherwise Akira's voice is inaudible.
              In compact mode we render it headless (showBars=false). */}
          {isCompact ? (
            <AudioVisualizer
              room={room}
              isConnected={isConnected}
              onLevelsChange={setAudioLevels}
              showBars={false}
            />
          ) : (
            <div className="w-full max-w-md bg-white/40 backdrop-blur-xl px-5 py-4 rounded-[28px] border border-white/50 shadow-[0_8px_32px_rgba(0,0,0,0.04)]">
              <AudioVisualizer
                room={room}
                isConnected={isConnected}
                onLevelsChange={setAudioLevels}
              />
            </div>
          )}

          {/* Controls - Modern Glassmorphic Design */}
          <div className={`flex items-center ${isCompact ? 'gap-5' : 'gap-5 md:gap-7'}`}>
            {/* Mic Toggle */}
            <Button
              variant="ghost"
              onClick={toggleMicrophone}
              className={`group relative ${isCompact ? 'w-10 h-10' : 'w-10 h-10 md:w-12 md:h-12'} rounded-full flex items-center justify-center
    transition-all duration-300 ease-out shadow-md border backdrop-blur-md p-0 [&_svg]:size-auto
    ${isMuted
                  ? "bg-red-500/90 border-red-400 text-white hover:bg-red-600 active:scale-90"
                  : "bg-card/70 border-border text-foreground hover:bg-card hover:shadow-xl hover:scale-110 active:scale-95"
                }`}
              title={isMuted ? "Unmute" : "Mute"}
              aria-label={isMuted ? "Unmute microphone" : "Mute microphone"}
              aria-pressed={isMuted}
            >
              {!isCompact && <span className="absolute inset-0 rounded-full opacity-0 group-hover:opacity-100 transition duration-300 bg-gradient-to-tr from-white/20 to-transparent"></span>}

              {isMuted ? (
                <MicOff className="w-5 h-5 md:w-6 md:h-6 transition-transform duration-300 group-hover:rotate-6" />
              ) : (
                <Mic className="w-5 h-5 md:w-6 md:h-6 transition-all duration-300 group-hover:scale-110" />
              )}
            </Button>

            {/* End Call Button */}
            <Button
              onClick={handleEndCall}
              className={`group relative ${isCompact ? 'h-10 px-6' : 'h-11 md:h-12 px-6 md:px-8'} cursor-pointer rounded-full font-semibold flex items-center gap-3
    bg-gradient-to-r from-red-500 to-red-600 text-white
    shadow-lg hover:shadow-red-500/30 hover:scale-105 transition-all duration-300 border border-red-400/50 [&_svg]:size-auto`}
              title="End Call"
            >
              {!isCompact && <span className="absolute inset-0 rounded-full opacity-0 group-hover:opacity-100 transition duration-300 bg-white/10"></span>}

              <PhoneOff className="w-5 h-5 md:w-6 md:h-6 transition-transform duration-300 group-hover:-rotate-12" />

              <span className={`uppercase tracking-wider ${isCompact ? 'text-[10px]' : 'text-xs md:text-sm'}`}>
                End Call
              </span>
            </Button>
          </div>

          {error && (
            <ErrorAlert message={error} className={`w-full max-w-md rounded-2xl text-center text-[10px] font-semibold animate-shake ${isCompact ? 'py-2' : ''}`} />
          )}
        </div>
      </div>
    </div>
  );
};
