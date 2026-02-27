"use client";

import React, { useState, useEffect } from "react";
import { Play, Pause, Mic, MicOff, PhoneOff, Loader2 } from "lucide-react";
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

  // Wait for auth to be resolved before showing voice UI (avoids "Please sign in" flash when user is actually signed in)
  if (authLoading) {
    return (
      <div className="w-full max-w-4xl mx-auto px-4 py-8">
        <div className="flex flex-col items-center justify-center space-y-6 py-12">
          <Loader2 className="w-10 h-10 text-gray-500 dark:text-gray-400 animate-spin" />
          <p className="text-gray-600 dark:text-gray-400">
            Checking sign-in...
          </p>
        </div>
      </div>
    );
  }

  // Voice unavailable when LiveKit URL is not configured (e.g. missing NEXT_PUBLIC_LIVEKIT_URL)
  if (!process.env.NEXT_PUBLIC_LIVEKIT_URL?.trim()) {
    return (
      <div className="w-full max-w-4xl mx-auto px-4 py-8">
        <div className="flex flex-col items-center justify-center space-y-4 py-12 text-center">
          <p className="text-gray-600 dark:text-gray-400 font-medium">
            Voice unavailable
          </p>
          <p className="text-sm text-gray-500 dark:text-gray-500">
            Voice is not configured. Set NEXT_PUBLIC_LIVEKIT_URL in the frontend environment to enable the voice agent.
          </p>
        </div>
      </div>
    );
  }

  if (!session?.user?.id) {
    return (
      <div className="w-full max-w-4xl mx-auto px-4 py-8">
        <div className="text-center py-12">
          <p className="text-gray-600 dark:text-gray-400 mb-4">
            Please sign in to start a voice call with Akira.
          </p>
          <p className="text-sm text-gray-500">
            Use the account menu to sign in, or go to the login page.
          </p>
        </div>
      </div>
    );
  }

  // Connecting state
  if (isConnecting) {
    return (
      <div className="w-full max-w-4xl mx-auto px-4">
        <div className="flex flex-col items-center justify-center space-y-6 py-12">
          <Loader2 className="w-12 h-12 text-gray-900 dark:text-white animate-spin" />
          <div className="text-center">
            <h3 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
              Connecting...
            </h3>
            <p className="text-gray-600 dark:text-gray-400">
              Setting up your call with Akira
            </p>
          </div>
        </div>
      </div>
    );
  }

  // Not connected - Show jackandjill.ai style interface
  if (!isConnected) {
    return (
      <div className="w-full max-w-4xl mx-auto px-4 py-8">
        <div className="flex flex-col items-center space-y-12">
          {/* "Hi, I'm Akira" Title */}
          <div className="text-center">
            <h1
              className="text-6xl md:text-7xl font-bold text-gray-900 dark:text-white mb-8"
              style={{ fontFamily: "var(--font-family-serif)" }}
            >
              Hi, I'm Akira
            </h1>
          </div>

          {/* Audio Player */}
          <div className="w-full max-w-2xl">
            <div className="audio-player-wrap flex items-center gap-4">
              {/* Play Button - Black circle with white triangle */}
              <button
                onClick={handlePlayClick}
                disabled={isConnecting}
                className="group relative w-16 h-16 rounded-full text-white bg-black hover:bg-gray-900 flex items-center justify-center shadow-lg hover:shadow-xl duration-200 hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none flex-shrink-0"
                aria-label="Start onboarding"
              >
                {isConnecting ? (
                  <Loader2 className="w-6 h-6 text-white animate-spin" />
                ) : (
                  <Play className="w-6 h-6 text-white ml-0.5" fill="white" />
                )}
              </button>

              {/* Progress Bar with Waveform */}
              <div className="flex-1 relative h-12 bg-gray-100 dark:bg-gray-800 rounded-lg overflow-hidden border border-gray-200 dark:border-gray-700">
                {/* Waveform SVG Background */}
                <svg
                  className="absolute inset-0 w-full h-full"
                  viewBox="0 0 478 47"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                  preserveAspectRatio="none"
                >
                  <g>
                    {/* Waveform bars - grey background */}
                    <rect
                      x="7.81689"
                      y="2"
                      width="2"
                      height="43"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="93.8242"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="84.7734"
                      y="17"
                      width="2"
                      height="13"
                      fill="#D1D5DB"
                    />
                    <rect x="2" y="14" width="2" height="20" fill="#D1D5DB" />
                    <rect
                      x="11.0547"
                      y="6"
                      width="2"
                      height="35"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="16.8716"
                      y="18"
                      width="2"
                      height="11"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="20.4907"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="24.8867"
                      y="17"
                      width="2"
                      height="13"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="30.4575"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="48.5586"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="60.8472"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="53.082"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="33.6836"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="66.668"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="38.2148"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="71.1914"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="56.3159"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="44.0356"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="88.0034"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="98.3511"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="101.581"
                      y="3"
                      width="2"
                      height="42"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="107.406"
                      y="6"
                      width="2"
                      height="35"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="110.636"
                      y="19"
                      width="2"
                      height="9"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="115.54"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="119.69"
                      y="18"
                      width="2"
                      height="12"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="124.222"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="142.323"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="188.882"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="175.304"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="179.831"
                      y="17"
                      width="2"
                      height="13"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="157.198"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="146.846"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="130.034"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="160.693"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="134.565"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="164.959"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="152.667"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="137.799"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="184.354"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="193.176"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="198.581"
                      y="2"
                      width="2"
                      height="43"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="201.818"
                      y="6"
                      width="2"
                      height="35"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="206.667"
                      y="18"
                      width="2"
                      height="11"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="212.163"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="216.689"
                      y="17"
                      width="2"
                      height="13"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="221.221"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="251.611"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="243.846"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="224.447"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="257.432"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="228.978"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="261.955"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="247.08"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="234.799"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="278.767"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="289.119"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="292.348"
                      y="3"
                      width="2"
                      height="43"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="298.173"
                      y="6"
                      width="2"
                      height="35"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="301.403"
                      y="19"
                      width="2"
                      height="9"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="305.93"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="310.461"
                      y="18"
                      width="2"
                      height="12"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="314.989"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="320.802"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="333.09"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="379.649"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="366.071"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="370.599"
                      y="17"
                      width="2"
                      height="13"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="402.281"
                      y="9"
                      width="2"
                      height="29"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="406.809"
                      y="17"
                      width="2"
                      height="13"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="411.34"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="441.73"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="433.965"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="414.566"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="447.551"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="419.715"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="452.074"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="437.199"
                      y="21"
                      width="2"
                      height="5"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="424.918"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                    <rect
                      x="468.886"
                      y="13"
                      width="2"
                      height="21"
                      fill="#D1D5DB"
                    />
                  </g>
                </svg>

                {/* Orange Progress Line */}
                <div
                  className="absolute top-0 left-0 h-full bg-orange-500 transition-all duration-300 opacity-80"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>

            {/* Helper Text */}
            <p className="text-center text-sm text-gray-600 dark:text-gray-400 mt-4">
              Want to hear how I work? Hit play — I'll explain.
            </p>
          </div>

          {/* Main Headline */}
          <div className="text-center space-y-6 max-w-3xl">
            <h2
              className="text-4xl md:text-5xl font-bold text-gray-900 dark:text-white leading-tight"
              style={{ fontFamily: "var(--font-family-serif)" }}
            >
              Don't miss the unmissable jobs at the hottest companies
            </h2>

            <p className="text-lg md:text-xl text-gray-600 dark:text-gray-400 leading-relaxed">
              I'll listen to what you want and then search 10,000 new jobs every
              hour to find job opportunities worth seeing. I'll help with your
              applications and introduce you to hiring managers working with
              Akira 🔥
            </p>
          </div>

          {/* CTA Buttons */}
          <div className="flex flex-col sm:flex-row items-center gap-4">
            <button
              onClick={handlePlayClick}
              disabled={isConnecting}
              className="px-8 py-4 bg-orange-500 cursor-pointer hover:bg-orange-600 text-white rounded-xl font-semibold text-lg shadow-lg hover:shadow-xl transform transition-all duration-200 hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none"
            >
              Find jobs
            </button>

            <button
              onClick={handlePlayClick}
              disabled={isConnecting}
              className="px-8 py-4 cursor-pointer hover:shadow-lg hover:bg-gray-200 rounded-xl font-semibold text-lg shadow-lg hover:shadow-xl  hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none"
            >
              Start Onboarding
            </button>
          </div>

          {error && (
            <div className="mt-4 px-4 py-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl">
              <p className="text-sm text-red-600 dark:text-red-400 text-center">
                {error}
              </p>
            </div>
          )}
        </div>
      </div>
    );
  }

  // Connected - Active call screen
  return (
    <div className="w-full max-w-4xl mx-auto px-4 py-8">
      <div className="flex flex-col items-center space-y-8">
        {/* Status indicator */}
        <div className="flex items-center gap-2 px-4 py-2 bg-green-100 dark:bg-green-900/30 border border-green-200 dark:border-green-800 rounded-full">
          <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
          <span className="text-sm font-medium text-green-700 dark:text-green-400">
            Connected to Akira
          </span>
        </div>

        {/* Main avatar/visualization area */}
        <div className="relative">
          <div className="w-40 h-40 rounded-full bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 flex items-center justify-center shadow-2xl transform transition-transform hover:scale-105">
            <div className="text-6xl text-white">🎙️</div>
          </div>
          {/* Pulsing rings */}
          <div className="absolute inset-0 w-40 h-40 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 opacity-30 animate-ping" />
          <div
            className="absolute inset-0 w-40 h-40 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 opacity-20 animate-ping"
            style={{ animationDelay: "0.5s" }}
          />
        </div>

        {/* Audio Visualizer */}
        <div className="w-full max-w-md">
          <AudioVisualizer room={room} isConnected={isConnected} />
        </div>

        {/* Control buttons */}
        <div className="flex items-center gap-4">
          {/* Mute/Unmute button */}
          <button
            onClick={toggleMicrophone}
            className={`group relative p-4 rounded-2xl font-semibold shadow-lg transform transition-all duration-300 hover:scale-110 ${
              isMuted
                ? "bg-red-500 hover:bg-red-600 text-white"
                : "bg-white dark:bg-gray-800 text-white cursor-pointer dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 border border-gray-200 dark:border-gray-700"
            }`}
            title={isMuted ? "Unmute" : "Mute"}
          >
            {isMuted ? (
              <MicOff className="w-6 h-6 text-white" />
            ) : (
              <Mic className="w-6 h-6 text-white" />
            )}
          </button>

          {/* End Call button */}
          <button
            onClick={handleEndCall}
            className="group relative px-8 py-4 bg-gradient-to-r from-red-500 to-red-600 cursor-pointer text-white rounded-2xl font-semibold shadow-xl hover:shadow-2xl transform transition-all duration-300 hover:scale-110 flex items-center gap-2"
            title="End Call"
          >
            <PhoneOff className="w-5 h-5" />
            <span>End Call</span>
          </button>
        </div>

        {/* Helper text */}
        <p className="text-sm text-gray-500 dark:text-gray-400 text-center max-w-md">
          Speak naturally and Akira will guide you through completing your
          profile. The conversation will be saved automatically.
        </p>

        {error && (
          <div className="mt-4 px-4 py-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl w-full">
            <p className="text-sm text-red-600 dark:text-red-400 text-center">
              {error}
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
