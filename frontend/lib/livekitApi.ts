"use client";

/**
 * LiveKit API Service
 * Handles token generation for LiveKit video/audio rooms
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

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
 * Get authentication headers for API requests
 */
function getAuthHeaders(): HeadersInit {
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  };

  if (typeof window !== 'undefined' && typeof window.localStorage !== 'undefined') {
    const token = window.localStorage.getItem('auth_token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }

  return headers;
}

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
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    };
    const response = await fetch(`${API_BASE_URL}/livekit/token`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ identity, room }),
    });

    if (!response.ok) {
      const errorData = await response.text();
      throw new Error(
        `Failed to get LiveKit token: ${response.status} - ${errorData}`
      );
    }

    const data: TokenResponse = await response.json();
    return data;
  } catch (error) {
    console.error('Error getting LiveKit token:', error);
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
    const response = await fetch(`${API_BASE_URL}/livekit/health`);

    if (!response.ok) {
      throw new Error(`Health check failed: ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('Error checking LiveKit health:', error);
    throw error;
  }
}
