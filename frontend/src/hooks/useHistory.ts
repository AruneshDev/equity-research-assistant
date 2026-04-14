/* useHistory — fetches and manages recent memo history. */

import { useCallback, useEffect, useState } from 'react';
import type { MemoHistoryItem } from '../types';
import { fetchHistory, clearHistory as clearHistoryApi } from '../api/client';

export function useHistory() {
  const [history, setHistory] = useState<MemoHistoryItem[]>([]);

  const refresh = useCallback(async () => {
    try {
      const items = await fetchHistory();
      setHistory(items);
    } catch {
      // silently fail
    }
  }, []);

  const clear = useCallback(async () => {
    await clearHistoryApi();
    setHistory([]);
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { history, refresh, clear };
}
