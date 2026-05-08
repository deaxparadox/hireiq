// Lightweight pub/sub bridge so the non-React apiClient can broadcast
// transient connectivity events that the UI surfaces as toasts.
//
// Used for the 503 + subscription_status_unavailable case where we silently
// retry a few times and want to show a "retrying..." indicator without
// confusing it with the (separate) 402 paywall flow.

export type ApiTransientEvent =
  | { kind: 'subscription_check_retrying'; message: string }
  | { kind: 'subscription_check_recovered' }
  | { kind: 'subscription_check_failed'; message: string };

type Listener = (event: ApiTransientEvent) => void;

const listeners = new Set<Listener>();

export function subscribeToApiTransientEvents(listener: Listener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function emitApiTransientEvent(event: ApiTransientEvent): void {
  for (const listener of listeners) {
    try {
      listener(event);
    } catch {
      // never let a buggy listener break the request flow
    }
  }
}
