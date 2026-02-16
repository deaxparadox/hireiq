"use client";

import React, { useState, useEffect } from 'react';
import { Mic, MicOff, Phone, PhoneOff, Loader2 } from 'lucide-react';
import { useLiveKit } from '../../hooks/useLiveKit';
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';

interface VoiceCallProps {
  onClose?: () => void;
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
  const [roomName, setRoomName] = useState<string>(`${crypto.randomUUID()}`);

  // Generate room name on mount
  useEffect(() => {
    if (session?.user?.email && !roomName) {
      const timestamp = Date.now();
      const userEmail = session.user.email.split('@')[0]; // Use email prefix
      setRoomName(`voice-${userEmail}-${timestamp}`);
    }
  }, [session, roomName]);

  const handleStartCall = async () => {
    console.log('🚀 Starting voice call...');
    console.log('Room:', roomName);
    if (!roomName) {
      toast.error('Error', 'Room name not generated');
      return;
    }
    if (isConnecting) {
      return; // avoid double click / race condition
    }
    try {
      console.log('🚀 Starting voice call...');
      console.log('Room:', roomName);
  
      await connect(roomName);
  
      console.log('✅ LiveKit connection successful');
  
      toast.success('Connected', 'Voice call started');
    } catch (err: any) {
      console.error('❌ Voice call failed:', err);
  
      toast.error(
        'Connection Failed',
        err?.message || 'Failed to start voice call'
      );
    }

    try {
      await connect(roomName);
      toast.success('Connected', 'Voice call started');
    } catch (err: any) {
      toast.error('Connection Failed', err.message || 'Failed to start voice call');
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

  if (isConnecting) {
    return (
      <div className="flex flex-col items-center justify-center p-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg min-w-[300px]">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600 mb-4" />
        <p className="text-sm text-gray-600 dark:text-gray-300">
          Connecting to voice call...
        </p>
      </div>
    );
  }

  if (!isConnected) {
    return (
      <div className="flex flex-col items-center justify-center p-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg min-w-[300px]">
        <Phone className="w-12 h-12 text-blue-600 mb-4" />
        <h3 className="text-lg font-semibold mb-2">Start Voice Call</h3>
        <p className="text-sm text-gray-600 dark:text-gray-300 mb-4 text-center">
          Connect with Akira, your career advisor
        </p>
        <button
          onClick={handleStartCall}
          // disabled={!roomName || isConnecting}
          className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700   flex items-center gap-2"
        >
          <Phone className="w-4 h-4" />
          Start Call
        </button>
        {error && (
          <p className="text-sm text-red-600 mt-2 text-center">{error}</p>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center p-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg min-w-[300px]">
      <div className="flex items-center gap-4 mb-6">
        <div className="w-16 h-16 bg-green-500 rounded-full flex items-center justify-center">
          <Phone className="w-8 h-8 text-white" />
        </div>
        <div>
          <h3 className="text-lg font-semibold">Voice Call Active</h3>
          <p className="text-sm text-gray-600 dark:text-gray-300">
            Connected to Akira
          </p>
        </div>
      </div>

      <div className="flex gap-4">
        <button
          onClick={toggleMicrophone}
          className={`p-3 rounded-full ${
            isMuted
              ? 'bg-red-500 hover:bg-red-600'
              : 'bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600'
          } transition-colors`}
          title={isMuted ? 'Unmute' : 'Mute'}
        >
          {isMuted ? (
            <MicOff className="w-5 h-5 text-white" />
          ) : (
            <Mic className="w-5 h-5 text-gray-700 dark:text-gray-300" />
          )}
        </button>

        <button
          onClick={handleEndCall}
          className="p-3 rounded-full bg-red-500 hover:bg-red-600 transition-colors"
          title="End Call"
        >
          <PhoneOff className="w-5 h-5 text-white" />
        </button>
      </div>

      {error && (
        <p className="text-sm text-red-600 mt-4 text-center">{error}</p>
      )}
    </div>
  );
};
