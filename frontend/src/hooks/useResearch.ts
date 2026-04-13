/* ===================================================================
   useResearch — memo generation state management.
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
  reset: () => void;
}

export function useResearch(): UseResearchReturn {
  const [memo, setMemo] = useState<ResearchMemo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState<number | null>(null);
  const { events, isStreaming, startStream, reset: resetStream } = useStream();

  const reset = useCallback(() => {
    setMemo(null);
    setError(null);
    setElapsed(null);
    resetStream();
  }, [resetStream]);

  const runPipeline = useCallback(
    (ticker: string, provider: Provider) => {
      reset();
      const start = performance.now();

      startStream(async (onEvent) => {
        try {
          const result = await streamResearch({ ticker, provider }, onEvent);
          if (result) {
            setMemo(result);
          }
          setElapsed(Math.round((performance.now() - start) / 1000 * 100) / 100);
        } catch (err) {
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
    reset,
  };
}
