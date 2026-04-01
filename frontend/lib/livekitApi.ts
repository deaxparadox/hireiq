"use client";

/**
 * LiveKit API Service
 * Handles token generation for LiveKit video/audio rooms
 */

import { debugError } from '@/lib/debugLog';
import { apiClient } from '@/lib/apiClient';

// ============================================
// TYPE DEFINITIONS
// ============================================

export interface TokenRequest {
  identity: string;
  room: string;
}

export interface TokenResponse {
  token: string;
  identity: string;
  room: string;
}

// ============================================
// API FUNCTIONS
// ============================================

/**
 * Generate a LiveKit access token (requires authenticated user).
 * @param identity - User identity (Supabase user ID)
 * @param room - Room name to join
 * @param accessToken - Optional Supabase session access_token; if provided, sent as Bearer for backend auth
 * @returns Token response with JWT token
 */
export async function getLiveKitToken(
  identity: string,
  room: string,
  accessToken?: string | null
): Promise<TokenResponse> {
  try {
    // TD1-5: Centralize fetch wrapper + error handling.
    return await apiClient<TokenResponse>('/livekit/token', {
      method: 'POST',
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      body: JSON.stringify({ identity, room }),
    });
  } catch (error) {
    debugError('Error getting LiveKit token:', error);
    throw error;
  }
}

/**
 * Check LiveKit service health
 */
export async function checkLiveKitHealth(): Promise<{
  status: string;
  service: string;
  configured: boolean;
}> {
  try {
    return await apiClient('/livekit/health');
  } catch (error) {
    debugError('Error checking LiveKit health:', error);
    throw error;
  }
}
