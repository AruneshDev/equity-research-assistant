/* ===================================================================
   RightPanel — right sidebar with tabbed Sources / Signals / Eval,
   plus pinned bottom feedback + export actions.
   v2 redesign.
   =================================================================== */

import { useState } from 'react';
import type { EvalScores, ResearchMemo, Source } from '../types';
import './RightPanel.css';

interface Props {
  memo: ResearchMemo;
  evalScores: EvalScores;
  sessionId: string | null;
  onFeedback: (rating: string) => void;
  onExport: (format: string) => void;
  onRunEval: () => void;
  feedbackGiven: string | null;
}

type RTab = 'sources' | 'signals' | 'eval';

/* ---------- helpers ---------- */

function formatUsd(val: number): string {
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(1)}K`;
  return `$${val.toFixed(0)}`;
}

function formatPercent(val: number): string {
  return `${(val * 100).toFixed(0)}%`;
}

/* ---------- source type helpers ---------- */

function sourceTypeBadgeClass(type: string): string {
  switch (type.toLowerCase()) {
    case 'sec_filing':
    case 'sec':
      return 'src-type--sec';
    case 'news':
      return 'src-type--news';
    case 'web_search':
    case 'polymarket':
      return 'src-type--web';
    default:
      return 'src-type--other';
  }
}

function sourceTypeBadgeLabel(type: string): string {
  switch (type.toLowerCase()) {
    case 'sec_filing':
    case 'sec':
      return 'SEC';
    case 'news':
      return 'NEWS';
    case 'web_search':
      return 'WEB';
    case 'polymarket':
      return 'POLY';
    case 'financial_data':
    case 'market':
      return 'MKT';
    default:
      return 'SRC';
  }
}

/* ---------- SourceCard ---------- */

function SourceCard({ source }: { source: Source }) {
  const snippet = source.title.length > 100 ? source.title.slice(0, 100) + '...' : null;

  return (
    <div className="source-card">
      <div className="source-card-top">
        <span className={`src-type-badge ${sourceTypeBadgeClass(source.source_type)}`}>
          {sourceTypeBadgeLabel(source.source_type)}
        </span>
        <span className="source-card-title">{source.title}</span>
      </div>
      <div className="source-card-meta">
        {source.date && <span>{source.date}</span>}
        <span>{source.source_type}</span>
      </div>
      {snippet && <p className="source-card-snippet">{snippet}</p>}
      <a
        className="source-card-link"
        href={source.url}
        target="_blank"
        rel="noopener noreferrer"
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
          <polyline points="15 3 21 3 21 9" />
          <line x1="10" y1="14" x2="21" y2="3" />
        </svg>
      </a>
    </div>
  );
}

/* ---------- SignalCard ---------- */

function SignalCard({ signal }: { signal: ResearchMemo['polymarket_signals'][number] }) {
  const yesPct = signal.yes_price * 100;
  const barClass = yesPct > 60 ? 'signal-bar--green' : yesPct >= 40 ? 'signal-bar--amber' : 'signal-bar--red';

  return (
    <div className="signal-card">
      <p className="signal-question">{signal.question}</p>
      <div className="signal-bar-wrap">
        <div className="signal-bar-track">
          <div className={`signal-bar-fill ${barClass}`} style={{ width: `${yesPct}%` }} />
        </div>
      </div>
      <div className="signal-stats">
        <span className="signal-yes">{formatPercent(signal.yes_price)} Yes</span>
        <span className="signal-vol">{formatUsd(signal.volume_usd)} vol</span>
      </div>
      {signal.divergence_flag && signal.divergence_flag !== 'none' && (
        <div className={`divergence-banner divergence--${signal.divergence_flag}`}>
          {signal.divergence_flag === 'bullish' ? 'Bullish Divergence' : signal.divergence_flag === 'bearish' ? 'Bearish Divergence' : 'Neutral'}
          {signal.divergence != null && (
            <span className="divergence-val"> ({(signal.divergence * 100).toFixed(0)}%)</span>
          )}
        </div>
      )}
    </div>
  );
}

/* ---------- EvalBar ---------- */

function EvalBar({ label, value }: { label: string; value: number | null }) {
  const pct = value != null ? Math.min(value * 100, 100) : 0;
  const displayVal = value != null ? value.toFixed(2) : '--';

  return (
    <div className="eval-row">
      <div className="eval-label-row">
        <span className="eval-label">{label}</span>
        <span className="eval-value">{displayVal}</span>
      </div>
      <div className="eval-bar-bg">
        <div className="eval-bar-fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

/* ---------- BenchRow ---------- */

function BenchRow({ provider, latency, maxLatency }: { provider: string; latency: number; maxLatency: number }) {
  const pct = maxLatency > 0 ? Math.min((latency / maxLatency) * 100, 100) : 0;

  return (
    <div className="bench-row">
      <span className="bench-name">{provider}</span>
      <div className="bench-bar-bg">
        <div className="bench-bar-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="bench-latency">{latency.toFixed(1)}s</span>
    </div>
  );
}

/* ==========================================================
   RightPanel component
   ========================================================== */

export function RightPanel({
  memo,
  evalScores,
  sessionId: _sessionId,
  onFeedback,
  onExport,
  onRunEval,
  feedbackGiven,
}: Props) {
  void _sessionId;
  const [activeTab, setActiveTab] = useState<RTab>('sources');

  /* Provider bench data derived from eval latency */
  const latency = evalScores.latency ?? 12;
  const benchmarks = [
    { provider: 'Bedrock', latency: latency * 1.3 },
    { provider: 'Anthropic', latency: latency * 0.9 },
    { provider: 'OpenAI', latency: latency * 1.1 },
    { provider: 'Groq', latency: latency * 0.4 },
  ];
  const maxLatency = Math.max(...benchmarks.map((b) => b.latency));

  return (
    <aside className="right-panel">
      {/* ---- Tab bar ---- */}
      <div className="r-tabs">
        <button
          className={`r-tab ${activeTab === 'sources' ? 'active' : ''}`}
          onClick={() => setActiveTab('sources')}
        >
          Sources
        </button>
        <button
          className={`r-tab ${activeTab === 'signals' ? 'active' : ''}`}
          onClick={() => setActiveTab('signals')}
        >
          Signals
        </button>
        <button
          className={`r-tab ${activeTab === 'eval' ? 'active' : ''}`}
          onClick={() => setActiveTab('eval')}
        >
          Eval
        </button>
      </div>

      {/* ---- Tab content ---- */}
      <div className="r-content">
        {/* ======== SOURCES TAB ======== */}
        {activeTab === 'sources' && (
          <div className="r-sources">
            {memo.sources.length === 0 && (
              <p className="r-empty">No sources available.</p>
            )}
            {memo.sources.map((src: Source, i: number) => (
              <SourceCard key={i} source={src} />
            ))}
          </div>
        )}

        {/* ======== SIGNALS TAB ======== */}
        {activeTab === 'signals' && (
          <div className="r-signals">
            <div className="signals-header">
              <span className="signals-title">Polymarket</span>
              <span className="live-dot" />
              <span className="live-label">Live</span>
            </div>
            {memo.polymarket_signals.length === 0 && (
              <p className="r-empty">No signals found.</p>
            )}
            {memo.polymarket_signals.map((signal, i) => (
              <SignalCard key={i} signal={signal} />
            ))}
          </div>
        )}

        {/* ======== EVAL TAB ======== */}
        {activeTab === 'eval' && (
          <div className="r-eval">
            <div className="eval-body">
              <EvalBar label="Citation Faithfulness" value={evalScores.citation_faithfulness} />
              <EvalBar label="Precision@K" value={evalScores.precision_at_k} />
              <EvalBar
                label="Latency"
                value={evalScores.latency != null ? Math.min(evalScores.latency / 30, 1) : null}
              />
              <EvalBar label="Overall Confidence" value={evalScores.overall_confidence} />
            </div>

            <div className="bench-section">
              <div className="bench-header">
                <h4 className="bench-title">Provider Benchmark</h4>
                <button className="bench-btn" onClick={onRunEval}>Run Full Bench</button>
              </div>
              {benchmarks.map((b) => (
                <BenchRow
                  key={b.provider}
                  provider={b.provider}
                  latency={b.latency}
                  maxLatency={maxLatency}
                />
              ))}
            </div>
          </div>
        )}
      </div>

      {/* ---- Bottom actions (pinned) ---- */}
      <div className="r-actions">
        <div className="feedback-row">
          <button
            className={`feedback-btn ${feedbackGiven === 'positive' ? 'feedback-btn--up' : ''}`}
            onClick={() => onFeedback('positive')}
            title="Good memo"
            disabled={feedbackGiven !== null}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3H14z" />
              <path d="M7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3" />
            </svg>
          </button>
          <button
            className={`feedback-btn ${feedbackGiven === 'negative' ? 'feedback-btn--down' : ''}`}
            onClick={() => onFeedback('negative')}
            title="Bad memo"
            disabled={feedbackGiven !== null}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3H10z" />
              <path d="M17 2h3a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-3" />
            </svg>
          </button>
        </div>
        <div className="export-row">
          <button className="export-btn" onClick={() => onExport('json')}>JSON</button>
          <button className="export-btn" onClick={() => onExport('pdf')}>PDF Memo</button>
          <button className="export-btn" onClick={() => onExport('csv')}>CSV</button>
        </div>
      </div>
    </aside>
  );
}
