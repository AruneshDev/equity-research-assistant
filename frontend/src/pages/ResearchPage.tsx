/* ===================================================================
   ResearchPage — main page with two-column layout after memo loads.
   Left: agent trace + memo viewer. Right: chat panel.
   =================================================================== */

import { useState } from 'react';
import { AgentTrace } from '../components/AgentTrace';
import { MemoViewer } from '../components/MemoViewer';
import { ChatPanel } from '../components/ChatPanel';
import { ProviderSelector } from '../components/ProviderSelector';
import { TickerSearch } from '../components/TickerSearch';
import { useResearch } from '../hooks/useResearch';
import type { Provider } from '../types';
import './ResearchPage.css';

export function ResearchPage() {
  const [ticker, setTicker] = useState('');
  const [provider, setProvider] = useState<Provider>('anthropic');
  const { memo, events, isLoading, error, elapsed, runPipeline, reset } = useResearch();

  const handleSubmit = (e?: React.FormEvent) => {
    e?.preventDefault();
    const t = ticker.trim().toUpperCase();
    if (!t) return;
    runPipeline(t, provider);
  };

  const handleReset = () => {
    setTicker('');
    reset();
  };

  return (
    <div className="research-page">
      {/* Top bar */}
      <header className="research-page__header">
        <div className="research-page__brand">
          <h1>Equity Research Assistant</h1>
          <span className="research-page__subtitle">
            Multi-agent investment research pipeline
          </span>
        </div>

        <form className="research-page__controls" onSubmit={handleSubmit}>
          <TickerSearch
            value={ticker}
            onChange={setTicker}
            onSubmit={handleSubmit}
            disabled={isLoading}
            placeholder="Search ticker or company…"
          />
          <ProviderSelector
            value={provider}
            onChange={setProvider}
            disabled={isLoading}
          />
          <button
            className="research-page__run-btn"
            type="submit"
            disabled={isLoading || !ticker.trim()}
          >
            {isLoading ? 'Running…' : 'Run'}
          </button>
          {memo && (
            <button
              className="research-page__reset-btn"
              type="button"
              onClick={handleReset}
            >
              Reset
            </button>
          )}
        </form>
      </header>

      {/* Error */}
      {error && (
        <div className="research-page__error">
          <strong>Error:</strong> {error}
        </div>
      )}

      {/* Main content — two-column layout when memo is available */}
      <main
        className={`research-page__main ${
          memo ? 'research-page__main--two-col' : ''
        }`}
      >
        {/* Left column: trace + memo */}
        <div className="research-page__left">
          <AgentTrace events={events} isStreaming={isLoading} />
          {memo && <MemoViewer memo={memo} elapsed={elapsed} />}
        </div>

        {/* Right column: chat (only when memo available) */}
        {memo && (
          <div className="research-page__right">
            <ChatPanel memo={memo} provider={provider} />
          </div>
        )}
      </main>

      {/* Empty state */}
      {!memo && !isLoading && events.length === 0 && (
        <div className="research-page__empty">
          <div className="research-page__empty-icon">📊</div>
          <h2>Enter a ticker to begin</h2>
          <p>
            The pipeline will fetch SEC filings and recent news, then synthesise
            a structured research memo with confidence scores and cited sources.
          </p>
          <p>
            After the memo generates, a grounded chat session opens automatically
            for follow-up questions.
          </p>
        </div>
      )}
    </div>
  );
}
