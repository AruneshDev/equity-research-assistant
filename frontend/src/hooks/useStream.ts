/* ===================================================================
   useStream — SSE lifecycle management for the agent trace.
   =================================================================== */

import { useCallback, useRef, useState } from 'react';
import type { AgentEvent } from '../types';

export interface UseStreamReturn {
  events: AgentEvent[];
  isStreaming: boolean;
  startStream: (fetcher: (onEvent: (e: AgentEvent) => void) => Promise<void>) => void;
  reset: () => void;
}

export function useStream(): UseStreamReturn {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef(false);

  const reset = useCallback(() => {
    setEvents([]);
    setIsStreaming(false);
    abortRef.current = false;
  }, []);

  const startStream = useCallback(
    (fetcher: (onEvent: (e: AgentEvent) => void) => Promise<void>) => {
      reset();
      setIsStreaming(true);
      abortRef.current = false;

      const onEvent = (event: AgentEvent) => {
        if (abortRef.current) return;
        setEvents((prev) => [...prev, event]);
      };

      fetcher(onEvent)
        .catch((err) => {
          if (!abortRef.current) {
            setEvents((prev) => [
              ...prev,
              {
                agent: 'Error',
                status: 'failed',
                message: err instanceof Error ? err.message : String(err),
                timestamp: new Date().toISOString(),
              },
            ]);
          }
        })
        .finally(() => {
          if (!abortRef.current) {
            setIsStreaming(false);
          }
        });
    },
    [reset],
  );

  return { events, isStreaming, startStream, reset };
}
