/* ===================================================================
   Typed fetch wrappers + SSE for the research pipeline.
   Uses fetch + ReadableStream (not EventSource) to support POST.
   =================================================================== */

import type {
  ResearchRequest,
  ResearchResponse,
  AgentEvent,
  ResearchMemo,
} from '../types';

const API_BASE = '/api/research';

/** Run the full pipeline (non-streaming) and return the memo. */
export async function runResearch(request: ResearchRequest): Promise<ResearchResponse> {
  const res = await fetch(API_BASE, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    throw new Error(`Research request failed: ${res.status}`);
  }
  return res.json();
}

/** Stream the pipeline, calling onEvent for each AgentEvent.
 *  Returns the completed memo from the final event. */
export async function streamResearch(
  request: ResearchRequest,
  onEvent: (event: AgentEvent) => void,
): Promise<ResearchMemo | null> {
  const res = await fetch(`${API_BASE}/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });

  if (!res.ok) {
    throw new Error(`Stream request failed: ${res.status}`);
  }

  const reader = res.body?.getReader();
  if (!reader) throw new Error('No response body');

  const decoder = new TextDecoder();
  let buffer = '';
  let memo: ResearchMemo | null = null;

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
        const event: AgentEvent = JSON.parse(payload);
        onEvent(event);

        // Extract memo from the final Orchestrator event
        if (event.agent === 'Orchestrator' && event.data?.memo) {
          memo = event.data.memo as unknown as ResearchMemo;
        }
      } catch {
        // Skip malformed events
      }
    }
  }

  return memo;
}
