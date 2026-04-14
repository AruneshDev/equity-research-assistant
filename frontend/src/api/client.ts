/* ===================================================================
   Typed fetch wrappers + SSE for the research pipeline.
   Uses fetch + ReadableStream (not EventSource) to support POST.
   =================================================================== */

import type {
  ResearchRequest,
  ResearchResponse,
  AgentEvent,
  ResearchMemo,
  MemoHistoryItem,
  EvalScores,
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
  signal?: AbortSignal,
): Promise<ResearchMemo | null> {
  const res = await fetch(`${API_BASE}/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal,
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

// ---------------------------------------------------------------------------
// History
// ---------------------------------------------------------------------------

export async function fetchHistory(): Promise<MemoHistoryItem[]> {
  const res = await fetch('/api/history');
  if (!res.ok) return [];
  return res.json();
}

export async function clearHistory(): Promise<void> {
  await fetch('/api/history', { method: 'DELETE' });
}

export async function fetchMemoBySession(sessionId: string): Promise<ResearchMemo | null> {
  const res = await fetch(`/api/history/${sessionId}`);
  if (!res.ok) return null;
  const data = await res.json();
  return data.memo || null;
}

// ---------------------------------------------------------------------------
// Feedback
// ---------------------------------------------------------------------------

export async function submitFeedback(sessionId: string, rating: string): Promise<void> {
  await fetch('/api/feedback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, rating }),
  });
}

// ---------------------------------------------------------------------------
// Eval
// ---------------------------------------------------------------------------

export async function runFaithfulnessEval(
  sessionId: string,
  provider: string,
): Promise<EvalScores> {
  const res = await fetch('/api/eval/faithfulness', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, provider }),
  });
  if (!res.ok) {
    return { citation_faithfulness: null, precision_at_k: null, latency: null, overall_confidence: null };
  }
  const data = await res.json();
  return {
    citation_faithfulness: data.score ?? null,
    precision_at_k: null,
    latency: null,
    overall_confidence: null,
  };
}

// ---------------------------------------------------------------------------
// Export
// ---------------------------------------------------------------------------

export function exportMemoJson(memo: ResearchMemo): void {
  const blob = new Blob([JSON.stringify(memo, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${memo.ticker}_memo_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);
}

export function exportMemoCsv(memo: ResearchMemo): void {
  const rows = [
    ['Field', 'Value'],
    ['Ticker', memo.ticker],
    ['Company', memo.company_name],
    ['Provider', memo.provider],
    ['Generated', memo.generated_at],
    ['Confidence', memo.overall_confidence],
    ['Investment Thesis', memo.investment_thesis],
    ['Summary', memo.summary],
  ];

  if (memo.key_statistics) {
    const ks = memo.key_statistics;
    rows.push(['Price', String(ks.price ?? '')]);
    rows.push(['Market Cap', ks.market_cap_fmt]);
    rows.push(['P/E', String(ks.pe_ratio ?? '')]);
    rows.push(['P/B', String(ks.pb_ratio ?? '')]);
    rows.push(['Beta', String(ks.beta ?? '')]);
  }

  memo.catalysts.forEach((c, i) => rows.push([`Catalyst ${i + 1}`, c.description]));
  memo.risks.forEach((r, i) => rows.push([`Risk ${i + 1}`, r.description]));

  const csv = rows.map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${memo.ticker}_memo_${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
