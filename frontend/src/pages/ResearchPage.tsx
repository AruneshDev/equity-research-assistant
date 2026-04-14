/* ===================================================================
   ResearchPage — V2: 3-panel layout with search in topbar.
   Left (220px): pipeline trace + history.
   Center (flex): memo content.
   Right (300px): tabbed sources/signals/eval.
   =================================================================== */

import { useCallback, useEffect, useState } from 'react';
import { Topbar } from '../components/Topbar';
import { LeftPanel } from '../components/LeftPanel';
import { MemoPanel } from '../components/MemoPanel';
import { RightPanel } from '../components/RightPanel';
import { useResearch } from '../hooks/useResearch';
import { useHistory } from '../hooks/useHistory';
import { useEval } from '../hooks/useEval';
import { fetchMemoBySession, submitFeedback, exportMemoJson, exportMemoCsv } from '../api/client';
import type { Provider } from '../types';
import './ResearchPage.css';

export function ResearchPage() {
  const [ticker, setTicker] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [provider, setProvider] = useState<Provider>('bedrock');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [feedbackGiven, setFeedbackGiven] = useState<string | null>(null);

  const { memo, events, isLoading, error, elapsed, runPipeline, stop } = useResearch();
  const { history, refresh: refreshHistory, clear: clearHistory } = useHistory();
  const { evalScores, setConfidenceFromMemo } = useEval();

  const handleRun = useCallback(() => {
    const t = ticker.trim().toUpperCase();
    if (!t) return;
    setFeedbackGiven(null);
    runPipeline(t, provider);
  }, [ticker, provider, runPipeline]);

  useEffect(() => {
    if (memo) {
      setConfidenceFromMemo(memo.overall_confidence, elapsed);
      refreshHistory();
    }
  }, [memo, elapsed, setConfidenceFromMemo, refreshHistory]);

  const handleSelectHistory = useCallback(async (sid: string) => {
    const loadedMemo = await fetchMemoBySession(sid);
    if (loadedMemo) {
      setSessionId(sid);
    }
  }, []);

  const handleFeedback = useCallback(async (rating: string) => {
    if (sessionId) {
      await submitFeedback(sessionId, rating);
      setFeedbackGiven(rating);
    }
  }, [sessionId]);

  const handleExport = useCallback((format: string) => {
    if (!memo) return;
    if (format === 'json') exportMemoJson(memo);
    if (format === 'csv') exportMemoCsv(memo);
    if (format === 'pdf') window.print();
  }, [memo]);

  return (
    <div className="app">
      <Topbar
        ticker={ticker}
        companyName={companyName}
        provider={provider}
        isLoading={isLoading}
        onTickerChange={setTicker}
        onCompanyChange={setCompanyName}
        onProviderChange={setProvider}
        onRun={handleRun}
        onStop={stop}
      />

      <div className="layout">
        {/* Left Panel */}
        <div className="col col--left">
          <LeftPanel
            events={events}
            isLoading={isLoading}
            elapsed={elapsed}
            history={history}
            activeSessionId={sessionId ?? undefined}
            onSelectHistory={handleSelectHistory}
            onClearHistory={clearHistory}
          />
        </div>

        {/* Center Panel */}
        <div className="col col--center">
          {memo ? (
            <MemoPanel memo={memo} elapsed={elapsed} />
          ) : (
            <div className="empty-state">
              {error && (
                <div className="empty-state__error">
                  <strong>Error:</strong> {error}
                </div>
              )}
              {!isLoading && events.length === 0 && (
                <>
                  <div className="empty-state__icon">
                    <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                      <path d="M3 3v18h18" /><path d="M18 17V9" /><path d="M13 17V5" /><path d="M8 17v-3" />
                    </svg>
                  </div>
                  <h2>Enter a ticker to begin</h2>
                  <p>Type a ticker in the top bar and click Run Research.</p>
                </>
              )}
            </div>
          )}
        </div>

        {/* Right Panel */}
        <div className="col col--right">
          {memo ? (
            <RightPanel
              memo={memo}
              evalScores={evalScores}
              sessionId={sessionId}
              onFeedback={handleFeedback}
              onExport={handleExport}
              onRunEval={() => {}}
              feedbackGiven={feedbackGiven}
            />
          ) : (
            <div className="panel-placeholder">
              <span>Sources, signals, and eval will appear here.</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
