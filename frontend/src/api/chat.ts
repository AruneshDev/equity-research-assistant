/* ===================================================================
   Typed fetch wrappers + SSE for the chat layer.
   =================================================================== */

import type {
  CreateSessionRequest,
  CreateSessionResponse,
  ChatRequest,
  ChatStreamEvent,
  ChatHistoryResponse,
} from '../types';

const API_BASE = '/api/chat';

/** Create a new chat session bound to a memo. */
export async function createSession(request: CreateSessionRequest): Promise<CreateSessionResponse> {
  const res = await fetch(`${API_BASE}/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    throw new Error(`Create session failed: ${res.status}`);
  }
  return res.json();
}

/** Load full conversation history. */
export async function getHistory(sessionId: string): Promise<ChatHistoryResponse> {
  const res = await fetch(`${API_BASE}/${sessionId}/history`);
  if (!res.ok) {
    throw new Error(`Get history failed: ${res.status}`);
  }
  return res.json();
}

/** Stream a chat reply, calling onToken for each token.
 *  Returns the full assembled reply text. */
export async function streamChat(
  request: ChatRequest,
  onToken: (token: string) => void,
): Promise<string> {
  const res = await fetch(`${API_BASE}/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });

  if (!res.ok) {
    throw new Error(`Chat stream failed: ${res.status}`);
  }

  const reader = res.body?.getReader();
  if (!reader) throw new Error('No response body');

  const decoder = new TextDecoder();
  let buffer = '';
  let fullReply = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith('data: ')) continue;

      const payload = trimmed.slice(6);
      if (payload === '[DONE]') continue;

      try {
        const event: ChatStreamEvent = JSON.parse(payload);
        if (event.event === 'token') {
          fullReply += event.content;
          onToken(event.content);
        } else if (event.event === 'error') {
          throw new Error(event.content);
        }
      } catch (e) {
        if (e instanceof Error && e.message !== payload) throw e;
      }
    }
  }

  return fullReply;
}
