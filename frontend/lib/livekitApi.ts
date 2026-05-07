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
 * @param accessToken - Deprecated. Backend auth now flows through the session cookie.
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

/**
 * Fire-and-forget: trigger LMR + persona background tasks after voice session ends.
 * Errors are silently swallowed — this is non-critical enrichment.
 */
export async function triggerPostVoiceTasks(): Promise<void> {
  try {
    await apiClient('/livekit/post-tasks', { method: 'POST' });
  } catch {
    // non-critical — do not surface to user
  }
}
