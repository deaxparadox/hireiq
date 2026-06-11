"use client";

import React, { useState, useEffect } from "react";
import { usePathname } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import Image from "next/image";
import { MessageSquare, Mic, X, PhoneOff, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useLiveKit } from "@/hooks/useLiveKit";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/Toast";
import { FluidOrb } from "./FluidOrb";
import AudioVisualizer from "./AudioVisualizer";
import type { Room } from 'livekit-client';

function generateUniqueRoomName(): string {
  const prefix = "voice";
  return `${prefix}-${Date.now()}-${Math.random().toString(36).substring(7)}`;
}

export const AkiraFloatingVoiceButton: React.FC = () => {
  const pathname = usePathname();
  const { user, session } = useAuth();
  const toast = useToast();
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
    postVoiceStatus,
  } = useLiveKit();

  const [isHovered, setIsHovered] = useState(false);
  const [showCallUI, setShowCallUI] = useState(false);
  const [audioLevels, setAudioLevels] = useState({ micLevel: 0, remoteLevel: 0 });

  useEffect(() => {
    if (postVoiceStatus === 'updating') {
      toast.info("Updating your profile...", "This takes up to a minute");
    } else if (postVoiceStatus === 'done') {
      toast.success("Profile updated", "Your matches will refresh shortly");
    } else if (postVoiceStatus === 'timeout') {
      toast.info("Profile update in progress", "Your matches will refresh soon");
    }
  }, [postVoiceStatus]);

  // Hide on Landing (/), About (/about), Auth pages, Explore pages (/app and /app/chat), Profile page, and Onboarding
  const isExcludedPage =
    pathname === "/" ||
    pathname === "/about" ||
    (pathname?.startsWith("/auth") ?? false) ||
    pathname === "/app" ||
    pathname === "/app/chat" ||
    pathname === "/app/onboarding";

  // Disconnect LiveKit when navigating to an excluded page — keeps the
  // browser mic indicator from persisting on the landing page.
  useEffect(() => {
    if (isExcludedPage && isConnected) {
      disconnect().catch(() => {});
    }
  }, [isExcludedPage, isConnected, disconnect]);

  // Only show for logged in users on non-excluded pages
  if (!user || isExcludedPage) {
    return null;
  }

  const handleToggleCall = async () => {
    if (isConnected) {
      try {
        await disconnect();
        setShowCallUI(false);
        toast.success("Call Ended", "Voice session disconnected");
      } catch (err) {
        toast.error("Error", "Failed to end call");
      }
    } else {
      if (!session?.access_token) {
        toast.error("Authentication required", "Please sign in to talk to Akira.");
        return;
      }

      setShowCallUI(true);
      const uniqueRoom = generateUniqueRoomName();
      try {
        await connect(uniqueRoom);
      } catch (err: unknown) {
        setShowCallUI(false);
        // Error is handled by useLiveKit and displayed via useEffect below if needed
      }
    }
  };

  return (
    <div className="fixed bottom-8 right-8 z-[var(--z-overlay)] flex flex-col items-end gap-4">
      {/* The Floating Button (rendered first so the call card appears below it) */}
      <motion.button
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
        onClick={handleToggleCall}
        aria-label={isConnected ? "End voice call" : "Talk to Akira"}
        initial={false}
        animate={{ width: isConnected ? 56 : isHovered ? 176 : 56 }}
        transition={{
          width: { type: "spring", stiffness: 320, damping: 28, mass: 0.85 },
          scale: { type: "spring", stiffness: 380, damping: 24 }
        }}
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        className={`relative group h-14 rounded-full flex items-center overflow-hidden ${
          isConnected
            ? "bg-transparent justify-center shadow-none"
            : isHovered
              ? "bg-card/95 backdrop-blur-md border border-primary/30 shadow-lg pl-0 pr-5 justify-start"
              : "bg-transparent justify-center shadow-none"
        }`}
      >
        <div className="flex items-center justify-center w-14 h-14 shrink-0">
          {isConnected ? null : (
            <div className="relative h-14 w-14 overflow-hidden rounded-full shadow-lg">
              <Image
                src="/akira.png"
                alt="Akira"
                fill
                className="object-cover object-center translate-y-0.7"
                sizes="60px"
              />
            </div>
          )}
        </div>

        <AnimatePresence initial={false} mode="wait">
          {isHovered && !isConnected && (
            <motion.span
              initial={{ opacity: 0, x: 6 }}
              animate={{
                opacity: 1,
                x: 0,
                transition: { duration: 0.22, ease: [0.22, 1, 0.36, 1], delay: 0.04 }
              }}
              exit={{
                opacity: 0,
                x: 6,
                transition: { duration: 0.16, ease: "easeInOut" }
              }}
              className="pr-1 text-foreground font-semibold whitespace-nowrap leading-none"
            >
              Talk to Akira
            </motion.span>
          )}
        </AnimatePresence>
      </motion.button>

      {/* Call UI Overlay (now below the button) */}
      <AnimatePresence>
        {showCallUI && (isConnected || isConnecting) && (
          <motion.div
            initial={{ opacity: 0, scale: 0.9, y: -20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: -20 }}
            className="p-6 rounded-[32px] bg-card/80 backdrop-blur-xl border border-white/50 shadow-[0_20px_50px_rgba(0,0,0,0.1)] w-80 flex flex-col items-center gap-4"
          >
            <div className="flex justify-between w-full items-center mb-2">
              <span className="text-[10px] font-bold uppercase tracking-widest text-primary">
                {isConnecting ? "Connecting..." : "Live with Akira"}
              </span>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => {
                  disconnect();
                  setShowCallUI(false);
                }}
                className="p-1 hover:bg-black/5 rounded-full transition-colors h-auto w-auto [&_svg]:size-auto"
                aria-label="Close"
              >
                <X className="w-4 h-4 text-muted-foreground" />
              </Button>
            </div>

            <div className="relative h-32 w-32 flex items-center justify-center scale-75">
               <FluidOrb
                isSpeaking={isSpeaking}
                isAgentSpeaking={isAgentSpeaking}
                audioLevel={isAgentSpeaking ? audioLevels.remoteLevel : audioLevels.micLevel}
              />
            </div>

            {isConnected && (
              <>
                <div className="w-full">
                  <AudioVisualizer
                    room={room as Room | null}
                    isConnected={isConnected}
                    onLevelsChange={setAudioLevels}
                    showBars={false}
                  />
                </div>

                <div className="flex items-center gap-4 mt-2">
                   <Button
                    variant="ghost"
                    onClick={toggleMicrophone}
                    aria-label={isMuted ? "Unmute microphone" : "Mute microphone"}
                    className={`w-10 h-10 rounded-full flex items-center justify-center transition-all p-0 [&_svg]:size-auto ${
                      isMuted
                        ? "bg-red-500 text-white hover:bg-red-600"
                        : "bg-muted text-secondary-foreground hover:bg-muted"
                    }`}
                  >
                    <Mic className={`w-5 h-5 ${isMuted ? "opacity-100" : "opacity-70"}`} />
                  </Button>
                  <Button
                    onClick={handleToggleCall}
                    className="h-10 px-6 rounded-full bg-red-500 text-white font-medium flex items-center gap-2 hover:bg-red-600 transition-colors shadow-lg shadow-red-500/20 [&_svg]:size-auto"
                  >
                    <PhoneOff className="w-4 h-4" />
                    <span className="text-sm">End</span>
                  </Button>
                </div>
              </>
            )}

            {isConnecting && (
              <div className="flex flex-col items-center gap-2 py-4">
                <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
                <p className="text-sm text-muted-foreground">Connecting to voice...</p>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

    </div>
  );
};
