/* ===================================================================
   useStream — SSE lifecycle with real AbortController for stop support.
   =================================================================== */

import { useCallback, useRef, useState } from 'react';
import type { AgentEvent } from '../types';

export interface UseStreamReturn {
  events: AgentEvent[];
  isStreaming: boolean;
  startStream: (
    fetcher: (onEvent: (e: AgentEvent) => void, signal: AbortSignal) => Promise<void>,
  ) => void;
  stop: () => void;
  reset: () => void;
}

export function useStream(): UseStreamReturn {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);

  const reset = useCallback(() => {
    // Abort any in-flight request
    controllerRef.current?.abort();
    controllerRef.current = null;
    setEvents([]);
    setIsStreaming(false);
  }, []);

  const stop = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setIsStreaming(false);
    // Append a "stopped" event to the trace
    setEvents((prev) => [
      ...prev,
      {
        agent: 'Pipeline',
        status: 'failed' as const,
        message: 'Stopped by user',
        timestamp: new Date().toISOString(),
      },
    ]);
  }, []);

  const startStream = useCallback(
    (fetcher: (onEvent: (e: AgentEvent) => void, signal: AbortSignal) => Promise<void>) => {
      // Reset previous state
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;

      setEvents([]);
      setIsStreaming(true);

      const onEvent = (event: AgentEvent) => {
        if (controller.signal.aborted) return;
        setEvents((prev) => [...prev, event]);
      };

      fetcher(onEvent, controller.signal)
        .catch((err) => {
          if (controller.signal.aborted) return; // User-initiated stop
          setEvents((prev) => [
            ...prev,
            {
              agent: 'Error',
              status: 'failed' as const,
              message: err instanceof Error ? err.message : String(err),
              timestamp: new Date().toISOString(),
            },
          ]);
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setIsStreaming(false);
          }
        });
    },
    [],
  );

  return { events, isStreaming, startStream, stop, reset };
}
