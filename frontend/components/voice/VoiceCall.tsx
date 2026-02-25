// "use client";

// import React, { useState, useEffect } from 'react';
// import { Mic, MicOff, Phone, PhoneOff, Loader2 } from 'lucide-react';
// import { useLiveKit } from '../../hooks/useLiveKit';
// import { useAuth } from '../../hooks/useAuth';
// import { useToast } from '../ui/Toast';
// import AudioVisualizer from './AudioVisualizer';

// interface VoiceCallProps {
//   onClose?: () => void;
// }

// /** Generate unique room name per session so agent can join the same room (matches working voice agent flow). */
// function generateUniqueRoomName(): string {
//   const prefix = 'voice';
//   return `${prefix}-${Date.now()}-${Math.random().toString(36).substring(7)}`;
// }

// export const VoiceCall: React.FC<VoiceCallProps> = ({ onClose }) => {
//   const {
//     room,
//     isConnected,
//     isConnecting,
//     error,
//     connect,
//     disconnect,
//     toggleMicrophone,
//     isMuted,
//   } = useLiveKit();
//   const { session } = useAuth();
//   const toast = useToast();
//   const [roomName, setRoomName] = useState<string>(() => `${crypto.randomUUID()}`);

//   // Ensure we have a room name (fallback from session if available)
//   useEffect(() => {
//     if (session?.user?.email && roomName === '') {
//       const timestamp = Date.now();
//       const userEmail = session.user.email.split('@')[0];
//       setRoomName(`voice-${userEmail}-${timestamp}`);
//     }
//   }, [session]);

//   const handleStartCall = async () => {
//     if (isConnecting) return;

//     // Use a fresh unique room name on each join so agent and client join the same room
//     const uniqueRoom = generateUniqueRoomName();
//     setRoomName(uniqueRoom);

//     try {
//       await connect(uniqueRoom);
//       toast.success('Connected', 'Voice call started');
//     } catch (err: unknown) {
//       const message = err instanceof Error ? err.message : 'Failed to start voice call';
//       console.error('Voice call failed:', err);
//       toast.error('Connection Failed', message);
//     }
//   };

//   const handleEndCall = async () => {
//     try {
//       await disconnect();
//       toast.success('Call Ended', 'Voice call disconnected');
//       if (onClose) {
//         onClose();
//       }
//     } catch (err: any) {
//       toast.error('Error', 'Failed to end call');
//     }
//   };

//   // Show error toast when error occurs
//   useEffect(() => {
//     if (error) {
//       toast.error('Voice Call Error', error);
//     }
//   }, [error, toast]);

//   if (isConnecting) {
//     return (
//       <div className="flex flex-col items-center justify-center p-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg min-w-[300px]">
//         <Loader2 className="w-8 h-8 animate-spin text-blue-600 mb-4" />
//         <p className="text-sm text-gray-600 dark:text-gray-300">
//           Connecting to voice call...
//         </p>
//       </div>
//     );
//   }

//   if (!isConnected) {
//     return (
//       <div className="flex flex-col items-center justify-center p-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg min-w-[300px]">
//         <Phone className="w-12 h-12 text-blue-600 mb-4" />
//         <h3 className="text-lg font-semibold mb-2">Start Voice Call</h3>
//         <p className="text-sm text-gray-600 dark:text-gray-300 mb-4 text-center">
//           Connect with Akira, your career advisor
//         </p>
//         <AudioVisualizer room={null} isConnected={false} />
//         <button
//           onClick={handleStartCall}
//           disabled={isConnecting}
//           className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 flex items-center gap-2"
//         >
//           <Phone className="w-4 h-4" />
//           Start Call
//         </button>
//         {error && (
//           <p className="text-sm text-red-600 mt-2 text-center">{error}</p>
//         )}
//       </div>
//     );
//   }

//   return (
//     <div className="flex flex-col items-center justify-center p-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg min-w-[300px]">
//       <div className="flex items-center gap-4 mb-6">
//         <div className="w-16 h-16 bg-green-500 rounded-full flex items-center justify-center">
//           <Phone className="w-8 h-8 text-white" />
//         </div>
//         <div>
//           <h3 className="text-lg font-semibold">Voice Call Active</h3>
//           <p className="text-sm text-gray-600 dark:text-gray-300">
//             Connected to Akira
//           </p>
//         </div>
//       </div>

//       <AudioVisualizer room={room} isConnected={isConnected} />

//       <div className="flex gap-4">
//         <button
//           onClick={toggleMicrophone}
//           className={`p-3 rounded-full ${
//             isMuted
//               ? 'bg-red-500 hover:bg-red-600'
//               : 'bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600'
//           } transition-colors`}
//           title={isMuted ? 'Unmute' : 'Mute'}
//         >
//           {isMuted ? (
//             <MicOff className="w-5 h-5 text-white" />
//           ) : (
//             <Mic className="w-5 h-5 text-gray-700 dark:text-gray-300" />
//           )}
//         </button>

//         <button
//           onClick={handleEndCall}
//           className="p-3 rounded-full bg-red-500 hover:bg-red-600 transition-colors"
//           title="End Call"
//         >
//           <PhoneOff className="w-5 h-5 text-white" />
//         </button>
//       </div>

//       {error && (
//         <p className="text-sm text-red-600 mt-4 text-center">{error}</p>
//       )}
//     </div>
//   );
// };

"use client";

import React, { useState, useEffect } from 'react';
import { Mic, MicOff, Phone, PhoneOff, Loader2, Waves } from 'lucide-react';
import { useLiveKit } from '../../hooks/useLiveKit';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import AudioVisualizer from './AudioVisualizer';

interface VoiceCallProps {
  onClose?: () => void;
}

/** Generate unique room name per session so agent can join the same room */
function generateUniqueRoomName(): string {
  const prefix = 'voice';
  return `${prefix}-${Date.now()}-${Math.random().toString(36).substring(7)}`;
}

export const VoiceCall: React.FC<VoiceCallProps> = ({ onClose }) => {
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
  const { session } = useAuth();
  const toast = useToast();
  const [roomName, setRoomName] = useState<string>(() => `${crypto.randomUUID()}`);

  // Ensure we have a room name
  useEffect(() => {
    if (session?.user?.email && roomName === '') {
      const timestamp = Date.now();
      const userEmail = session.user.email.split('@')[0];
      setRoomName(`voice-${userEmail}-${timestamp}`);
    }
  }, [session]);

  const handleStartCall = async () => {
    if (isConnecting) return;

    const uniqueRoom = generateUniqueRoomName();
    setRoomName(uniqueRoom);

    try {
      await connect(uniqueRoom);
      toast.success('Connected', 'Voice call started');
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to start voice call';
      console.error('Voice call failed:', err);
      toast.error('Connection Failed', message);
    }
  };

  const handleEndCall = async () => {
    try {
      await disconnect();
      toast.success('Call Ended', 'Voice call disconnected');
      if (onClose) {
        onClose();
      }
    } catch (err: any) {
      toast.error('Error', 'Failed to end call');
    }
  };

  // Show error toast when error occurs
  useEffect(() => {
    if (error) {
      toast.error('Voice Call Error', error);
    }
  }, [error, toast]);

  // Loading state
  if (isConnecting) {
    return (
      <div className="w-full max-w-2xl mx-auto">
        <div className="relative bg-gradient-to-br from-indigo-50 via-purple-50 to-pink-50 dark:from-gray-900 dark:via-gray-800 dark:to-gray-900 rounded-3xl p-12 shadow-2xl border border-gray-200/50 dark:border-gray-700/50">
          <div className="flex flex-col items-center justify-center space-y-6">
            <div className="relative">
              <div className="w-24 h-24 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg animate-pulse">
                <Loader2 className="w-12 h-12 text-white animate-spin" />
              </div>
              <div className="absolute inset-0 w-24 h-24 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 opacity-20 animate-ping" />
            </div>
            <div className="text-center">
              <h3 className="text-2xl font-semibold text-gray-900 dark:text-white mb-2">
                Connecting...
              </h3>
              <p className="text-gray-600 dark:text-gray-400">
                Setting up your call with Akira
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Not connected - Start call screen
  if (!isConnected) {
    return (
      <div className="w-full max-w-2xl mx-auto">
        <div className="relative bg-gradient-to-br from-indigo-50 via-purple-50 to-pink-50 dark:from-gray-900 dark:via-gray-800 dark:to-gray-900 rounded-3xl p-12 shadow-2xl border border-gray-200/50 dark:border-gray-700/50 overflow-hidden">
          {/* Animated background elements */}
          <div className="absolute inset-0 overflow-hidden">
            <div className="absolute -top-20 -right-20 w-64 h-64 bg-gradient-to-br from-indigo-400/20 to-purple-400/20 rounded-full blur-3xl animate-pulse" />
            <div className="absolute -bottom-20 -left-20 w-64 h-64 bg-gradient-to-br from-pink-400/20 to-purple-400/20 rounded-full blur-3xl animate-pulse" style={{ animationDelay: '1s' }} />
          </div>

          <div className="relative z-10 flex flex-col items-center justify-center space-y-8">
            {/* Avatar/Icon */}
            <div className="relative">
              <div className="w-32 h-32 rounded-full bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 flex items-center justify-center shadow-2xl transform transition-transform hover:scale-105">
                <Phone className="w-16 h-16 text-white" />
              </div>
              <div className="absolute inset-0 w-32 h-32 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 opacity-30 animate-ping" />
            </div>

            {/* Title and description */}
            <div className="text-center space-y-3">
              <h2 className="text-3xl font-bold text-gray-900 dark:text-white" style={{ fontFamily: 'var(--font-family-serif)' }}>
                Ready to Connect
              </h2>
              <p className="text-lg text-gray-600 dark:text-gray-400 max-w-md">
                Start a conversation with Akira, your AI career advisor. 
                We'll help you complete your profile through a natural conversation.
              </p>
            </div>

            {/* Audio Visualizer Placeholder */}
            <div className="w-full max-w-md">
              <AudioVisualizer room={null} isConnected={false} />
            </div>

            {/* Start Call Button */}
            <button
              onClick={handleStartCall}
              disabled={isConnecting}
              className="group relative px-8 py-4 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-2xl font-semibold text-lg shadow-xl hover:shadow-2xl transform transition-all duration-300 hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none"
            >
              <span className="relative z-10 flex items-center gap-3">
                <Phone className="w-5 h-5" />
                Start Voice Call
              </span>
              <div className="absolute inset-0 rounded-2xl bg-gradient-to-r from-indigo-700 to-purple-700 opacity-0 group-hover:opacity-100 transition-opacity" />
            </button>

            {error && (
              <div className="mt-4 px-4 py-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl">
                <p className="text-sm text-red-600 dark:text-red-400 text-center">{error}</p>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // Connected - Active call screen
  return (
    <div className="w-full max-w-2xl mx-auto">
      <div className="relative bg-gradient-to-br from-indigo-50 via-purple-50 to-pink-50 dark:from-gray-900 dark:via-gray-800 dark:to-gray-900 rounded-3xl p-12 shadow-2xl border border-gray-200/50 dark:border-gray-700/50 overflow-hidden">
        {/* Animated background elements */}
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute top-0 left-1/4 w-72 h-72 bg-gradient-to-br from-green-400/20 to-emerald-400/20 rounded-full blur-3xl animate-pulse" />
          <div className="absolute bottom-0 right-1/4 w-72 h-72 bg-gradient-to-br from-blue-400/20 to-indigo-400/20 rounded-full blur-3xl animate-pulse" style={{ animationDelay: '1.5s' }} />
        </div>

        <div className="relative z-10 flex flex-col items-center space-y-8">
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
              <Waves className="w-20 h-20 text-white" />
            </div>
            {/* Pulsing rings */}
            <div className="absolute inset-0 w-40 h-40 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 opacity-30 animate-ping" />
            <div className="absolute inset-0 w-40 h-40 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 opacity-20 animate-ping" style={{ animationDelay: '0.5s' }} />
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
                  ? 'bg-red-500 hover:bg-red-600 text-white'
                  : 'bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 border border-gray-200 dark:border-gray-700'
              }`}
              title={isMuted ? 'Unmute' : 'Mute'}
            >
              {isMuted ? (
                <MicOff className="w-6 h-6" />
              ) : (
                <Mic className="w-6 h-6" />
              )}
            </button>

            {/* End Call button */}
            <button
              onClick={handleEndCall}
              className="group relative px-8 py-4 bg-gradient-to-r from-red-500 to-red-600 text-white rounded-2xl font-semibold shadow-xl hover:shadow-2xl transform transition-all duration-300 hover:scale-110 flex items-center gap-2"
              title="End Call"
            >
              <PhoneOff className="w-5 h-5" />
              <span>End Call</span>
            </button>
          </div>

          {/* Helper text */}
          <p className="text-sm text-gray-500 dark:text-gray-400 text-center max-w-md">
            Speak naturally and Akira will guide you through completing your profile. 
            The conversation will be saved automatically.
          </p>

          {error && (
            <div className="mt-4 px-4 py-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl w-full">
              <p className="text-sm text-red-600 dark:text-red-400 text-center">{error}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
