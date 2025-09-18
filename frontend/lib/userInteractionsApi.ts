// frontend/lib/userInteractionsApi.ts
/**
 * API client for user interactions: feedback, bookmarks, and reports
 * Replaces console.log placeholder implementations with actual API calls
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// ============================================
// TYPE DEFINITIONS
// ============================================

export interface FeedbackRequest {
  message_id: number;
  feedback_type: 'thumbs_up' | 'thumbs_down';
  feedback_value: boolean;
  thread_id: string;
  message_content?: string;
  user_intent?: string;
}

export interface BookmarkRequest {
  message_id: number;
  thread_id: string;
  message_content: string;
  message_type: 'user' | 'bot';
  bookmark_title?: string;
  user_notes?: string;
  tags?: string[];
  category?: string;
}

export interface ReportRequest {
  message_id: number;
  thread_id: string;
  report_type: 'inappropriate_content' | 'incorrect_information' | 'harmful_advice' | 'bias_discrimination' | 'spam' | 'technical_error' | 'other';
  report_reason: string;
  reported_content: string;
  content_type?: 'user_message' | 'bot_response';
  severity?: 'low' | 'medium' | 'high' | 'critical';
}

export interface BookmarkUpdateRequest {
  bookmark_title?: string;
  user_notes?: string;
  tags?: string[];
  category?: string;
}

export interface ApiResponse<T = any> {
  success: boolean;
  message?: string;
  data?: T;
  error?: string;
}

export interface BookmarkResponse {
  id: string;
  message_id: number;
  message_type: 'user' | 'bot';
  bookmark_title?: string;
  user_notes?: string;
  tags: string[];
  category?: string;
  created_at: string;
  updated_at?: string;
}

export interface FeedbackHistoryResponse {
  feedback_history: any[];
  total_count: number;
  positive_count: number;
  negative_count: number;
  satisfaction_rate: number;
}

// ============================================
// API CLIENT CLASS
// ============================================

class UserInteractionsApi {
  private getAuthHeaders(): HeadersInit {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    };

    // Add authorization header if user is authenticated
    if (typeof window !== 'undefined') {
      const token = localStorage.getItem('auth_token');
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }
    }

    return headers;
  }

  private async makeRequest<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<ApiResponse<T>> {
    try {
      const url = `${API_BASE_URL}${endpoint}`;
      
      const response = await fetch(url, {
        headers: this.getAuthHeaders(),
        ...options,
      });

      const data = await response.json();

      if (!response.ok) {
        return {
          success: false,
          error: data.detail || data.error || `HTTP ${response.status}`,
        };
      }

      return {
        success: true,
        message: data.message,
        data: data.data || data,
      };
    } catch (error) {
      console.error('API request failed:', error);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Network error',
      };
    }
  }

  // ============================================
  // FEEDBACK METHODS
  // ============================================

  async submitFeedback(feedback: FeedbackRequest): Promise<ApiResponse> {
    return this.makeRequest('/api/feedback', {
      method: 'POST',
      body: JSON.stringify(feedback),
    });
  }

  async getFeedbackHistory(limit: number = 50): Promise<ApiResponse<FeedbackHistoryResponse>> {
    return this.makeRequest(`/api/feedback/history?limit=${limit}`);
  }

  // ============================================
  // BOOKMARK METHODS
  // ============================================

  async createBookmark(bookmark: BookmarkRequest): Promise<ApiResponse> {
    return this.makeRequest('/api/bookmarks', {
      method: 'POST',
      body: JSON.stringify(bookmark),
    });
  }

  async getBookmarks(params: {
    category?: string;
    tag?: string;
    page?: number;
    per_page?: number;
  } = {}): Promise<ApiResponse<{ bookmarks: BookmarkResponse[] }>> {
    const searchParams = new URLSearchParams();
    
    if (params.category) searchParams.set('category', params.category);
    if (params.tag) searchParams.set('tag', params.tag);
    if (params.page) searchParams.set('page', params.page.toString());
    if (params.per_page) searchParams.set('per_page', params.per_page.toString());

    const queryString = searchParams.toString();
    const endpoint = `/api/bookmarks${queryString ? `?${queryString}` : ''}`;
    
    return this.makeRequest(endpoint);
  }

  async updateBookmark(bookmarkId: string, updates: BookmarkUpdateRequest): Promise<ApiResponse> {
    return this.makeRequest(`/api/bookmarks/${bookmarkId}`, {
      method: 'PUT',
      body: JSON.stringify(updates),
    });
  }

  async deleteBookmark(bookmarkId: string): Promise<ApiResponse> {
    return this.makeRequest(`/api/bookmarks/${bookmarkId}`, {
      method: 'DELETE',
    });
  }

  // ============================================
  // REPORT METHODS
  // ============================================

  async submitReport(report: ReportRequest): Promise<ApiResponse> {
    return this.makeRequest('/api/reports', {
      method: 'POST',
      body: JSON.stringify(report),
    });
  }

  async getReportStatus(reportId: string): Promise<ApiResponse> {
    return this.makeRequest(`/api/reports/${reportId}/status`);
  }

  // ============================================
  // ANALYTICS METHODS
  // ============================================

  async getInteractionAnalytics(): Promise<ApiResponse> {
    return this.makeRequest('/api/interactions/analytics');
  }

  // ============================================
  // HEALTH CHECK
  // ============================================

  async healthCheck(): Promise<ApiResponse> {
    return this.makeRequest('/api/interactions/health');
  }
}

// ============================================
// SINGLETON INSTANCE
// ============================================

export const userInteractionsApi = new UserInteractionsApi();

// ============================================
// UTILITY FUNCTIONS
// ============================================

/**
 * Show user-friendly notification
 */
export function showNotification(message: string, type: 'success' | 'error' | 'info' = 'info') {
  // Create temporary notification element
  const notification = document.createElement('div');
  notification.textContent = message;
  notification.className = `fixed top-4 right-4 px-4 py-2 rounded-lg z-[1000] text-white ${
    type === 'success' ? 'bg-green-600' :
    type === 'error' ? 'bg-red-600' : 'bg-blue-600'
  }`;
  
  document.body.appendChild(notification);
  
  // Auto-remove after 3 seconds
  setTimeout(() => {
    if (document.body.contains(notification)) {
      document.body.removeChild(notification);
    }
  }, 3000);
}

/**
 * Get current session/thread ID from the page context
 * @deprecated Use the sessionId from useChat hook instead
 */
export function getCurrentThreadId(): string | null {
  if (typeof window === 'undefined') return null;
  
  // Try to get from various sources
  // 1. URL parameters
  const urlParams = new URLSearchParams(window.location.search);
  const threadId = urlParams.get('thread_id') || urlParams.get('session_id');
  if (threadId) return threadId;
  
  // 2. Local storage
  const storedThreadId = localStorage.getItem('current_thread_id') || localStorage.getItem('career_advisor_session');
  if (storedThreadId) return storedThreadId;
  
  // 3. Global context (if available)
  if ((window as any).currentThreadId) {
    return (window as any).currentThreadId;
  }
  
  return null;
}

/**
 * Helper to extract text content from potentially complex message objects
 */
export function extractMessageContent(message: any): string {
  if (typeof message === 'string') return message;
  if (message?.content) return message.content;
  if (message?.text) return message.text;
  if (message?.message) return message.message;
  
  // Fallback: stringify the object
  return JSON.stringify(message);
}

/**
 * Validate that required data is available before making API calls
 */
export function validateInteractionData(messageId: number, threadId: string | null): boolean {
  if (!messageId || messageId <= 0) {
    showNotification('Invalid message ID', 'error');
    return false;
  }
  
  if (!threadId) {
    showNotification('Session ID not found. Please refresh the page.', 'error');
    return false;
  }
  
  return true;
}

// ============================================
// CONVENIENCE FUNCTIONS FOR COMMON PATTERNS
// ============================================

/**
 * Submit thumbs up feedback with error handling
 */
export async function submitThumbsUp(
  messageId: number, 
  messageContent: string, 
  threadId: string | null,
  userIntent?: string
) {
  if (!validateInteractionData(messageId, threadId)) return false;
  
  const result = await userInteractionsApi.submitFeedback({
    message_id: messageId,
    feedback_type: 'thumbs_up',
    feedback_value: true,
    thread_id: threadId!,
    message_content: extractMessageContent(messageContent),
    user_intent: userIntent,
  });
  
  if (result.success) {
    showNotification('Thanks for your feedback!', 'success');
    return true;
  } else {
    showNotification(`Failed to submit feedback: ${result.error}`, 'error');
    return false;
  }
}

/**
 * Submit thumbs down feedback with error handling
 */
export async function submitThumbsDown(
  messageId: number, 
  messageContent: string, 
  threadId: string | null,
  userIntent?: string
) {
  if (!validateInteractionData(messageId, threadId)) return false;
  
  const result = await userInteractionsApi.submitFeedback({
    message_id: messageId,
    feedback_type: 'thumbs_down',
    feedback_value: false,
    thread_id: threadId!,
    message_content: extractMessageContent(messageContent),
    user_intent: userIntent,
  });
  
  if (result.success) {
    showNotification('Feedback received. We\'ll improve!', 'success');
    return true;
  } else {
    showNotification(`Failed to submit feedback: ${result.error}`, 'error');
    return false;
  }
}

/**
 * Create bookmark with error handling
 */
export async function createBookmark(
  messageId: number, 
  messageContent: string, 
  threadId: string | null,
  messageType: 'user' | 'bot' = 'bot',
  options: Partial<BookmarkRequest> = {}
) {
  if (!validateInteractionData(messageId, threadId)) return false;
  
  const result = await userInteractionsApi.createBookmark({
    message_id: messageId,
    thread_id: threadId!,
    message_content: extractMessageContent(messageContent),
    message_type: messageType,
    ...options,
  });
  
  if (result.success) {
    showNotification('Message bookmarked successfully!', 'success');
    return true;
  } else {
    if (result.error?.includes('already bookmarked')) {
      showNotification('This message is already bookmarked!', 'info');
    } else {
      showNotification(`Failed to bookmark: ${result.error}`, 'error');
    }
    return false;
  }
}

/**
 * Submit report with user input
 */
export async function submitReport(messageId: number, messageContent: string, threadId: string | null) {
  if (!validateInteractionData(messageId, threadId)) return false;
  
  const reason = prompt('Please describe the issue with this response:');
  
  if (!reason || reason.trim().length < 10) {
    showNotification('Please provide a detailed explanation (at least 10 characters)', 'error');
    return false;
  }
  
  const result = await userInteractionsApi.submitReport({
    message_id: messageId,
    thread_id: threadId!,
    report_type: 'other',
    report_reason: reason.trim(),
    reported_content: extractMessageContent(messageContent),
    content_type: 'bot_response',
    severity: 'medium',
  });
  
  if (result.success) {
    showNotification('Report submitted. Thank you for helping us improve!', 'success');
    return true;
  } else {
    showNotification(`Failed to submit report: ${result.error}`, 'error');
    return false;
  }
}

export default userInteractionsApi;