# LiveKit Voice Agent Integration Flow

## Overview
This document outlines the integration flow for the LiveKit voice agent feature, connecting the frontend to the backend token service and LiveKit server.

## Architecture Flow

```
┌─────────────┐         ┌──────────────┐         ┌─────────────┐         ┌──────────────┐
│   Frontend  │────────▶│  Backend API │────────▶│ LiveKit SDK │────────▶│ LiveKit      │
│  (React)    │  POST   │  /livekit/   │  JWT    │  (Client)   │  WS     │  Server      │
│             │  /token │  token       │  Token  │             │         │              │
└─────────────┘         └──────────────┘         └─────────────┘         └──────────────┘
                                                          │
                                                          │
                                                          ▼
                                                   ┌──────────────┐
                                                   │ Voice Agent  │
                                                   │ (Python)     │
                                                   └──────────────┘
```

## Step-by-Step Flow

### 1. Frontend Initiates Call
- User clicks "Start Voice Call" button (in ChatInterface or Sidebar)
- Frontend generates a unique room name (e.g., `user-{userId}-{timestamp}`)
- Frontend calls backend token endpoint

### 2. Backend Token Generation
**Endpoint:** `POST /livekit/token`

**Request:**
```json
{
  "identity": "user@example.com",
  "room": "user-123-voice-call"
}
```

**Response:**
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "identity": "user@example.com",
  "room": "user-123-voice-call"
}
```

### 3. Frontend Connects to LiveKit
- Frontend receives token from backend
- Uses LiveKit JavaScript SDK to connect
- Connects to room using `LIVEKIT_URL` (from environment)
- Voice agent automatically joins (via Python agent server)

### 4. Voice Agent Joins
- Python agent server detects new room participant
- Agent joins room with instructions (AKIRA_PROMPT)
- Conversation begins

## Integration Points in Frontend

### Option 1: ChatInterface Component (Recommended)
**Location:** `frontend/components/chat/ChatInterface.tsx`

**Why:** Natural place for voice interaction alongside text chat

**Implementation:**
- Add "Voice Call" button in the chat header or action bar
- Create `useLiveKit` hook for LiveKit connection logic
- Add voice call UI component (mic controls, status, etc.)

### Option 2: Sidebar Component
**Location:** `frontend/components/sidebar/Sidebar.tsx`

**Why:** Global navigation, accessible from anywhere

**Implementation:**
- Add "Voice Call" menu item
- Opens voice call modal/component
- Can be triggered from anywhere in the app

### Option 3: New Voice Call Component
**Location:** `frontend/components/voice/VoiceCall.tsx` (new file)

**Why:** Separation of concerns, reusable component

**Implementation:**
- Standalone component for voice calls
- Can be imported and used in ChatInterface or Sidebar
- Handles all LiveKit connection logic

## Required Frontend Dependencies

```json
{
  "dependencies": {
    "livekit-client": "^2.x.x"
  }
}
```

## Frontend Code Structure

### 1. API Service (New File)
**File:** `frontend/lib/livekitApi.ts`

```typescript
export interface TokenRequest {
  identity: string;
  room: string;
}

export interface TokenResponse {
  token: string;
  identity: string;
  room: string;
}

export async function getLiveKitToken(
  identity: string,
  room: string
): Promise<TokenResponse> {
  const response = await fetch(
    `${process.env.NEXT_PUBLIC_API_URL}/livekit/token`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${getAuthToken()}`
      },
      body: JSON.stringify({ identity, room })
    }
  );
  
  if (!response.ok) {
    throw new Error('Failed to get LiveKit token');
  }
  
  return response.json();
}
```

### 2. LiveKit Hook (New File)
**File:** `frontend/hooks/useLiveKit.ts`

```typescript
import { useState, useEffect } from 'react';
import { Room, RoomEvent, RemoteParticipant } from 'livekit-client';
import { getLiveKitToken } from '../lib/livekitApi';
import { useAuth } from './useAuth';

export const useLiveKit = () => {
  const [room, setRoom] = useState<Room | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const { session } = useAuth();

  const connect = async (roomName: string) => {
    if (!session?.user?.email) {
      throw new Error('User not authenticated');
    }

    setIsConnecting(true);
    try {
      // Get token from backend
      const tokenData = await getLiveKitToken(
        session.user.email,
        roomName
      );

      // Connect to LiveKit room
      const livekitUrl = process.env.NEXT_PUBLIC_LIVEKIT_URL;
      if (!livekitUrl) {
        throw new Error('LIVEKIT_URL not configured');
      }

      const newRoom = new Room();
      
      await newRoom.connect(livekitUrl, tokenData.token);
      
      setRoom(newRoom);
      setIsConnected(true);
      
      // Listen for agent participant
      newRoom.on(RoomEvent.ParticipantConnected, (participant: RemoteParticipant) => {
        if (participant.name === 'Akira' || participant.isAgent) {
          console.log('✅ Voice agent connected');
        }
      });

    } catch (error) {
      console.error('Failed to connect to LiveKit:', error);
      throw error;
    } finally {
      setIsConnecting(false);
    }
  };

  const disconnect = async () => {
    if (room) {
      room.disconnect();
      setRoom(null);
      setIsConnected(false);
    }
  };

  useEffect(() => {
    return () => {
      if (room) {
        room.disconnect();
      }
    };
  }, [room]);

  return {
    room,
    isConnected,
    isConnecting,
    connect,
    disconnect
  };
};
```

### 3. Voice Call Component (New File)
**File:** `frontend/components/voice/VoiceCall.tsx`

```typescript
'use client';

import { useState } from 'react';
import { useLiveKit } from '../../hooks/useLiveKit';
import { Mic, MicOff, PhoneOff } from 'lucide-react';

export const VoiceCall = () => {
  const { room, isConnected, isConnecting, connect, disconnect } = useLiveKit();
  const [isMuted, setIsMuted] = useState(false);
  const [roomName, setRoomName] = useState('');

  const handleStartCall = async () => {
    const name = roomName || `voice-${Date.now()}`;
    try {
      await connect(name);
    } catch (error) {
      console.error('Failed to start call:', error);
    }
  };

  const handleMuteToggle = () => {
    if (room) {
      if (isMuted) {
        room.localParticipant.setMicrophoneEnabled(true);
      } else {
        room.localParticipant.setMicrophoneEnabled(false);
      }
      setIsMuted(!isMuted);
    }
  };

  return (
    <div className="voice-call-container">
      {!isConnected ? (
        <div>
          <button onClick={handleStartCall} disabled={isConnecting}>
            {isConnecting ? 'Connecting...' : 'Start Voice Call'}
          </button>
        </div>
      ) : (
        <div className="voice-call-controls">
          <button onClick={handleMuteToggle}>
            {isMuted ? <MicOff /> : <Mic />}
          </button>
          <button onClick={disconnect}>
            <PhoneOff />
          </button>
        </div>
      )}
    </div>
  );
};
```

## Environment Variables Needed

### Frontend (.env.local)
```bash
NEXT_PUBLIC_LIVEKIT_URL=wss://your-livekit-server.com
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Backend (.env)
```bash
LIVEKIT_URL=wss://your-livekit-server.com
LIVEKIT_API_KEY=your_api_key
LIVEKIT_API_SECRET=your_api_secret
OPENAI_API_KEY=your_openai_key
```

## Integration Checklist

- [ ] Install `livekit-client` package in frontend
- [ ] Create `frontend/lib/livekitApi.ts` for token API calls
- [ ] Create `frontend/hooks/useLiveKit.ts` hook
- [ ] Create `frontend/components/voice/VoiceCall.tsx` component
- [ ] Add voice call button to ChatInterface or Sidebar
- [ ] Add `NEXT_PUBLIC_LIVEKIT_URL` to frontend environment
- [ ] Test token generation endpoint
- [ ] Test LiveKit connection
- [ ] Test voice agent joining room
- [ ] Add error handling and loading states
- [ ] Add UI for call status (connecting, connected, disconnected)

## Next Steps

1. **Create the API service** (`livekitApi.ts`)
2. **Create the hook** (`useLiveKit.ts`)
3. **Create the component** (`VoiceCall.tsx`)
4. **Integrate into ChatInterface** (add button and component)
5. **Test the full flow** (frontend → backend → LiveKit → agent)
