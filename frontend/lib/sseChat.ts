import { API_URL } from '@/lib/config';
import { getAuthHeaders } from '@/lib/authHeaders';

/**
 * SSE chat client. Posts a chat message to /chat/stream and yields parsed
 * events as they arrive. Caller renders each event into UI state.
 *
 * Why hand-rolled instead of EventSource: EventSource only supports GET, and
 * the request body needs to be POST + JSON. The standard pattern is fetch +
 * ReadableStream + a small SSE parser, which is what this file does.
 */

export type ChatStreamEvent =
  | { type: 'thread_id'; thread_id: string }
  | { type: 'text'; chunk: string }
  | { type: 'text_reset' }
  | { type: 'panel_data'; data: unknown }
  | { type: 'done'; response: string; thread_id: string; panel_data: unknown }
  | { type: 'error'; message: string };

export interface ChatStreamRequest {
  message: string;
  thread_id?: string | null;
  signal?: AbortSignal;
  /** Overall timeout in ms. Aborts the stream if no `done`/`error` event
   *  arrives within this window. Defaults to 90 000 ms (90 s). */
  timeoutMs?: number;
}

/**
 * Async generator over SSE events from /chat/stream. Throws on transport
 * errors (non-2xx, network failure). Aborts cleanly when `signal.abort()`
 * is called — the underlying fetch is cancelled.
 */
export async function* streamChat(req: ChatStreamRequest): AsyncGenerator<ChatStreamEvent> {
  const url = `${API_URL}/chat/stream`;
  const timeoutMs = req.timeoutMs ?? 90_000;

  // Combine caller's abort signal with an automatic timeout so a hung
  // backend doesn't leave the user stuck forever.
  const signals: AbortSignal[] = [AbortSignal.timeout(timeoutMs)];
  if (req.signal) signals.push(req.signal);
  const combinedSignal = AbortSignal.any(signals);

  const response = await fetch(url, {
    method: 'POST',
    credentials: 'include',
    signal: combinedSignal,
    headers: {
      ...getAuthHeaders({}),
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify({ message: req.message, thread_id: req.thread_id ?? null }),
  });

  if (!response.ok) {
    // Drain to surface server error message; not all errors come back as SSE.
    const text = await response.text().catch(() => '');
    throw new ChatStreamError(
      response.status,
      text || `HTTP ${response.status}`,
      response.status === 429
        ? Number.parseInt(response.headers.get('retry-after') || '', 10) || undefined
        : undefined,
    );
  }
  if (!response.body) {
    throw new ChatStreamError(0, 'response body missing', undefined);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      // SSE events are separated by a blank line. Process complete events
      // and keep the trailing partial in the buffer for the next read.
      let separatorIndex = buffer.indexOf('\n\n');
      while (separatorIndex !== -1) {
        const rawEvent = buffer.slice(0, separatorIndex);
        buffer = buffer.slice(separatorIndex + 2);
        const parsed = parseSseEvent(rawEvent);
        if (parsed) yield parsed;
        separatorIndex = buffer.indexOf('\n\n');
      }
    }
    // Flush any final event without trailing blank line (shouldn't normally
    // happen since the server always emits `done` or `error` with newlines).
    if (buffer.trim()) {
      const parsed = parseSseEvent(buffer);
      if (parsed) yield parsed;
    }
  } finally {
    try {
      reader.releaseLock();
    } catch {
      /* lock already released */
    }
  }
}

export class ChatStreamError extends Error {
  constructor(
    public status: number,
    message: string,
    public retryAfter: number | undefined,
  ) {
    super(message);
    this.name = 'ChatStreamError';
  }
}

export function isAbortError(error: unknown): boolean {
  if (!error) return false;
  if (error instanceof DOMException && error.name === 'AbortError') return true;
  // Some browsers wrap the DOMException; check the message too.
  return error instanceof Error && error.name === 'AbortError';
}

function parseSseEvent(raw: string): ChatStreamEvent | null {
  // A single SSE event is a sequence of `field: value` lines. We only care
  // about `event:` and `data:`. Multi-line `data:` is concatenated by the
  // spec but our server emits single-line JSON, so we keep the simple path.
  let eventName = 'message';
  let dataLine = '';
  for (const line of raw.split('\n')) {
    if (!line || line.startsWith(':')) continue; // comment or blank
    const colon = line.indexOf(':');
    if (colon === -1) continue;
    const field = line.slice(0, colon);
    // Per spec, a single space after the colon is optional; strip if present.
    const value = line.slice(colon + 1).replace(/^ /, '');
    if (field === 'event') eventName = value;
    else if (field === 'data') dataLine = dataLine ? `${dataLine}\n${value}` : value;
  }
  if (!dataLine) return null;
  let payload: unknown;
  try {
    payload = JSON.parse(dataLine);
  } catch {
    return null;
  }
  switch (eventName) {
    case 'thread_id':
      return { type: 'thread_id', thread_id: (payload as { thread_id?: string }).thread_id ?? '' };
    case 'text':
      return { type: 'text', chunk: (payload as { chunk?: string }).chunk ?? '' };
    case 'text_reset':
      return { type: 'text_reset' };
    case 'panel_data':
      return { type: 'panel_data', data: (payload as { data?: unknown }).data };
    case 'done': {
      const p = payload as { response?: string; thread_id?: string; panel_data?: unknown };
      return {
        type: 'done',
        response: p.response ?? '',
        thread_id: p.thread_id ?? '',
        panel_data: p.panel_data,
      };
    }
    case 'error':
      return { type: 'error', message: (payload as { message?: string }).message ?? 'Unknown error' };
    default:
      return null;
  }
}
