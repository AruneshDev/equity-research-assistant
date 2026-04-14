/* useEval — runs faithfulness eval on current memo. */

import { useCallback, useState } from 'react';
import type { EvalScores } from '../types';
import { runFaithfulnessEval } from '../api/client';

export function useEval() {
  const [evalScores, setEvalScores] = useState<EvalScores>({
    citation_faithfulness: null,
    precision_at_k: null,
    latency: null,
    overall_confidence: null,
  });
  const [isEvaluating, setIsEvaluating] = useState(false);

  const runEval = useCallback(async (sessionId: string, provider: string) => {
    setIsEvaluating(true);
    try {
      const scores = await runFaithfulnessEval(sessionId, provider);
      setEvalScores(scores);
    } catch {
      // silently fail
    } finally {
      setIsEvaluating(false);
    }
  }, []);

  const setConfidenceFromMemo = useCallback((confidence: string, latency: number | null) => {
    setEvalScores((prev) => ({
      ...prev,
      overall_confidence: confidence === 'high' ? 0.9 : confidence === 'medium' ? 0.7 : 0.4,
      latency,
    }));
  }, []);

  return { evalScores, isEvaluating, runEval, setConfidenceFromMemo };
}
