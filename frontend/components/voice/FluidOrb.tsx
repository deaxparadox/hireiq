"use client";

import React from "react";
import { motion, AnimatePresence } from "framer-motion";

interface FluidOrbProps {
  isSpeaking: boolean;
  isAgentSpeaking: boolean;
  audioLevel: number;
}

export const FluidOrb: React.FC<FluidOrbProps> = ({
  isSpeaking,
  isAgentSpeaking,
  audioLevel,
}) => {
  const scale = 1 + audioLevel * 0.3;

return (
    <div className="relative flex items-center justify-center w-40 h-40 md:w-48 md:h-48">

      {/* 1. Rotating Outer Ring */}
      <div className="absolute inset-0 rounded-full overflow-hidden animate-orb-rotate">
        <motion.div
          animate={{
            boxShadow: !isSpeaking && !isAgentSpeaking
              ? `0 6px 12px 0 #3b82f6 inset, 0 12px 18px 0 #ef4444 inset, 0 36px 36px 0 #3b82f6 inset, 0 0 3px 1.2px rgba(59, 130, 246, 0.3), 0 0 6px 1.8px rgba(239, 68, 68, 0.2)`
              : isAgentSpeaking
                ? `0 6px 12px 0 #a855f7 inset, 0 12px 18px 0 #ec4899 inset, 0 36px 36px 0 #8b5cf6 inset, 0 0 3px 1.2px rgba(168, 85, 247, 0.3), 0 0 6px 1.8px rgba(236, 72, 153, 0.2)`
                : `0 6px 12px 0 #22d3ee inset, 0 12px 18px 0 #3b82f6 inset, 0 36px 36px 0 #0ea5e9 inset, 0 0 3px 1.2px rgba(34, 211, 238, 0.3), 0 0 6px 1.8px rgba(59, 130, 246, 0.2)`
          }}
          transition={{ duration: 0.8 }}
          className="absolute inset-0 rounded-full"
        />
      </div>

      {/* 2. Inner Core (Fluid SVG Blob / Blended Glows) */}
      <motion.div
        animate={{ scale }}
        transition={{ type: "spring", stiffness: 200, damping: 25 }}
        className="relative w-[85%] h-[85%] rounded-full z-10 flex items-center justify-center overflow-hidden"
      >
        {/* Morphing Blob Path (Visual only) */}
        <svg viewBox="0 0 200 200" className="absolute inset-0 w-full h-full opacity-40">
          <motion.path
            fill="transparent"
            stroke="white"
            strokeWidth="0.5"
            animate={{
              d: [
                "M100,20 C140,20 180,60 180,100 C180,140 140,180 100,180 C60,180 20,140 20,100 C20,60 60,20 100,20 Z",
                "M100,25 C150,10 190,60 170,110 C150,160 120,190 80,170 C40,150 10,120 30,80 C50,40 70,30 100,25 Z",
                "M100,20 C140,20 180,60 180,100 C180,140 140,180 100,180 C60,180 20,140 20,100 C20,60 60,20 100,20 Z"
              ]
            }}
            transition={{
              duration: isSpeaking || isAgentSpeaking ? 2 : 4,
              repeat: Infinity,
              ease: "easeInOut"
            }}
          />
        </svg>

        {/* Inner Blended Glow */}
        <AnimatePresence>
          {(isSpeaking || isAgentSpeaking) && (
            <motion.div
              initial={{ opacity: 0, scale: 0.7 }}
              animate={{ opacity: 0.8, scale: 1.4 }}
              exit={{ opacity: 0, scale: 0.7 }}
              transition={{ duration: 0.8, ease: "easeOut" }}
              className="absolute inset-[-20%] blur-[40px]"
              style={{
                background: isAgentSpeaking
                  ? "radial-gradient(circle, #a855f7 0%, #ec4899 40%, #00000000 70%)"
                  : "radial-gradient(circle, #22d3ee 0%, #3b82f6 40%, #00000000 70%)"
              }}
            />
          )}
        </AnimatePresence>
      </motion.div>

      {/* 3. Ambient Outer Glow (Dynamic Blending) */}
      <motion.div
        animate={{
          opacity: isSpeaking || isAgentSpeaking ? [0.2, 0.4, 0.2] : [0.1, 0.18, 0.1],
          scale: isSpeaking || isAgentSpeaking ? [1.1, 1.3, 1.1] : [1, 1.05, 1],
        }}
        transition={{ duration: isSpeaking || isAgentSpeaking ? 2 : 4, repeat: Infinity }}
        className="absolute inset-[-25%] rounded-full blur-[50px] z-0 pointer-events-none"
        style={{
          background: !isSpeaking && !isAgentSpeaking
            ? "radial-gradient(circle, rgba(59, 130, 246, 0.2), transparent 70%)"
            : isAgentSpeaking
              ? "radial-gradient(circle, rgba(168, 85, 247, 0.35), transparent 70%)"
              : "radial-gradient(circle, rgba(34, 211, 238, 0.35), transparent 70%)"
        }}
      />

      {/* Rotation Animation (Pure CSS) */}
      <style jsx>{`
        @keyframes orb-rotate {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
        .animate-orb-rotate {
          animation: orb-rotate 8s linear infinite;
        }
      `}</style>
    </div>
  );
};
