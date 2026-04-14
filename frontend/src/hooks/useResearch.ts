/* ===================================================================
   useResearch — memo generation state management with stop support.
   =================================================================== */

import { useCallback, useState } from 'react';
import { streamResearch } from '../api/client';
import { useStream } from './useStream';
import type { AgentEvent, Provider, ResearchMemo } from '../types';

export interface UseResearchReturn {
  memo: ResearchMemo | null;
  events: AgentEvent[];
  isLoading: boolean;
  error: string | null;
  elapsed: number | null;
  runPipeline: (ticker: string, provider: Provider) => void;
  stop: () => void;
  reset: () => void;
}

export function useResearch(): UseResearchReturn {
  const [memo, setMemo] = useState<ResearchMemo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState<number | null>(null);
  const { events, isStreaming, startStream, stop: stopStream, reset: resetStream } = useStream();

  const reset = useCallback(() => {
    setMemo(null);
    setError(null);
    setElapsed(null);
    resetStream();
  }, [resetStream]);

  const stop = useCallback(() => {
    stopStream();
    setError(null);
  }, [stopStream]);

  const runPipeline = useCallback(
    (ticker: string, provider: Provider) => {
      reset();
      const start = performance.now();

      startStream(async (onEvent, signal) => {
        try {
          const result = await streamResearch({ ticker, provider }, onEvent, signal);
          if (result) {
            setMemo(result);
          }
          setElapsed(Math.round((performance.now() - start) / 1000 * 100) / 100);
        } catch (err) {
          // Don't set error for user-initiated abort
          if (err instanceof DOMException && err.name === 'AbortError') return;
          setError(err instanceof Error ? err.message : String(err));
        }
      });
    },
    [reset, startStream],
  );

  return {
    memo,
    events,
    isLoading: isStreaming,
    error,
    elapsed,
    runPipeline,
    stop,
    reset,
  };
}
