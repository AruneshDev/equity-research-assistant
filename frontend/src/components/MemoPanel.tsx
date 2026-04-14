/* ===================================================================
   MemoPanel — center panel showing the research memo content.
   v2 redesign: no tab bar, direct memo layout with SourceBadge tooltips,
   two-column catalysts/risks grid, and section rendering.
   =================================================================== */

import { useState } from 'react';
import type { CatalystRisk, Confidence, ResearchMemo, Source } from '../types';
import './MemoPanel.css';

interface Props {
  memo: ResearchMemo;
  elapsed?: number | null;
}

/* ---------- helpers ---------- */

const CONFIDENCE_LABELS: Record<Confidence, string> = {
  high: 'High',
  medium: 'Medium',
  low: 'Low',
};

const CONFIDENCE_CLASSES: Record<Confidence, string> = {
  high: 'chip--green',
  medium: 'chip--amber',
  low: 'chip--red',
};

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function formatRatio(val: number | null | undefined): string {
  if (val == null) return '--';
  return `${val.toFixed(1)}x`;
}

/* ---------- SourceBadge ---------- */

function sourceTypeClass(type: string): string {
  switch (type.toLowerCase()) {
    case 'sec_filing':
    case 'sec':
      return 'src-sec';
    case 'news':
      return 'src-news';
    case 'web_search':
    case 'polymarket':
      return 'src-pm';
    default:
      return 'src-earn';
  }
}

function SourceBadge({ source, index }: { source: Source; index: number }) {
  const [show, setShow] = useState(false);
  const cls = sourceTypeClass(source.source_type);
  const snippet = source.title.length > 120 ? source.title.slice(0, 120) + '...' : source.title;

  return (
    <span
      className={`src-badge ${cls}`}
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
    >
      {index}
      {show && (
        <span className="src-tooltip">
          <span className="src-tooltip-title">{source.title}</span>
          {source.date && <span className="src-tooltip-date">{source.date}</span>}
          <span className="src-tooltip-snippet">{snippet}</span>
          <a
            className="src-tooltip-link"
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
          >
            Open source
          </a>
        </span>
      )}
    </span>
  );
}

/* ---------- renderBodyWithCitations ---------- */

function renderBodyWithCitations(body: string, sources: Source[]) {
  const parts = body.split(/(\[\d+\])/g);
  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const idx = parseInt(match[1], 10);
      const source = sources[idx - 1];
      if (source) {
        return <SourceBadge key={i} source={source} index={idx} />;
      }
    }
    return <span key={i}>{part}</span>;
  });
}

/* ---------- probability helpers ---------- */

function probWidth(prob: string): number {
  switch (prob.toLowerCase()) {
    case 'high':
      return 85;
    case 'medium':
      return 65;
    case 'low':
      return 40;
    default:
      return 50;
  }
}

function probColorClass(prob: string): string {
  switch (prob.toLowerCase()) {
    case 'high':
      return 'bar--green';
    case 'medium':
      return 'bar--amber';
    case 'low':
      return 'bar--red';
    default:
      return 'bar--amber';
  }
}

/* ---------- Warning triangle SVG ---------- */

function WarningTriangle() {
  return (
    <svg
      className="risk-triangle"
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="var(--red)"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
      <line x1="12" y1="9" x2="12" y2="13" />
      <line x1="12" y1="17" x2="12.01" y2="17" />
    </svg>
  );
}

/* ---------- CatalystItem ---------- */

function CatalystItem({ item }: { item: CatalystRisk }) {
  const width = probWidth(item.probability);
  const colorCls = probColorClass(item.probability);

  return (
    <div className="insight-item">
      <p className="insight-text">{item.description}</p>
      <div className="insight-footer">
        <div className="confidence-bar-track">
          <div
            className={`confidence-bar-fill ${colorCls}`}
            style={{ width: `${width}%` }}
          />
        </div>
        <span className="insight-prob">{item.probability}</span>
      </div>
    </div>
  );
}

/* ---------- RiskItem ---------- */

function RiskItem({ item }: { item: CatalystRisk }) {
  return (
    <div className="risk-item">
      <WarningTriangle />
      <p className="risk-text">{item.description}</p>
    </div>
  );
}

/* ==========================================================
   MemoPanel component
   ========================================================== */

export function MemoPanel({ memo, elapsed }: Props) {
  const stats = memo.key_statistics;

  return (
    <div className="memo-panel">
      <div className="memo-scroll">
        {/* ---- Memo header ---- */}
        <div className="memo-head">
          <div className="ticker-row">
            <h1 className="ticker">{memo.ticker}</h1>
            <span className="company-name">{memo.company_name}</span>
            {stats?.sector && <span className="exchange-label">{stats.sector}</span>}
          </div>
          <div className="meta-chips">
            <span className={`chip ${CONFIDENCE_CLASSES[memo.overall_confidence]}`}>
              {CONFIDENCE_LABELS[memo.overall_confidence]} Confidence
            </span>
            <span className="chip chip--neutral">{memo.provider}</span>
            <span className="chip chip--neutral">{formatDate(memo.generated_at)}</span>
            <span className="chip chip--neutral">
              {memo.sources.length} source{memo.sources.length !== 1 ? 's' : ''}
            </span>
            {elapsed != null && (
              <span className="chip chip--neutral">{elapsed.toFixed(1)}s</span>
            )}
          </div>
        </div>

        {/* ---- Investment Thesis ---- */}
        {memo.investment_thesis && (
          <div className="memo-section">
            <h3 className="section-title">Investment Thesis</h3>
            <div className="thesis-text">
              {memo.investment_thesis.split('\n').filter(Boolean).map((para, i) => (
                <p key={i}>{renderBodyWithCitations(para, memo.sources)}</p>
              ))}
            </div>
          </div>
        )}

        {/* ---- Key Metrics ---- */}
        {stats && (
          <div className="metrics-row">
            <div className="metric-card">
              <span className="metric-label">Price</span>
              <span className="metric-value">
                {stats.price != null ? `$${stats.price.toFixed(2)}` : '--'}
              </span>
            </div>
            <div className="metric-card">
              <span className="metric-label">Market Cap</span>
              <span className="metric-value">
                {stats.market_cap_fmt || '--'}
              </span>
            </div>
            <div className="metric-card">
              <span className="metric-label">P/E</span>
              <span className="metric-value">{formatRatio(stats.pe_ratio)}</span>
            </div>
            <div className="metric-card">
              <span className="metric-label">Beta</span>
              <span className="metric-value">
                {stats.beta != null ? stats.beta.toFixed(2) : '--'}
              </span>
            </div>
          </div>
        )}

        {/* ---- Divider ---- */}
        <hr className="div" />

        {/* ---- Two-column: Catalysts + Risks ---- */}
        <div className="two-col">
          {/* Catalysts */}
          <div className="memo-section">
            <h3 className="section-title">
              Catalysts
              {memo.catalysts.length > 0 && (
                <span className="count-badge count-badge--green">{memo.catalysts.length}</span>
              )}
            </h3>
            <div className="insight-list">
              {memo.catalysts.length === 0 && (
                <p className="empty-msg">No catalysts identified.</p>
              )}
              {memo.catalysts.map((c, i) => (
                <CatalystItem key={i} item={c} />
              ))}
            </div>
          </div>

          {/* Risks */}
          <div className="memo-section">
            <h3 className="section-title">
              Risks
              {memo.risks.length > 0 && (
                <span className="count-badge count-badge--red">{memo.risks.length}</span>
              )}
            </h3>
            <div className="insight-list">
              {memo.risks.length === 0 && (
                <p className="empty-msg">No risks identified.</p>
              )}
              {memo.risks.map((r, i) => (
                <RiskItem key={i} item={r} />
              ))}
            </div>
          </div>
        </div>

        {/* ---- Additional sections ---- */}
        {memo.sections.map((section, i) => (
          <div key={i} className="memo-section">
            <h3 className="section-title">{section.heading}</h3>
            <div className="section-body">
              {renderBodyWithCitations(section.body, memo.sources)}
            </div>
          </div>
        ))}

        {/* ---- Methodology ---- */}
        {memo.methodology_note && (
          <div className="memo-section memo-section--muted">
            <h3 className="section-title">Methodology</h3>
            <p className="section-body section-body--muted">{memo.methodology_note}</p>
          </div>
        )}
      </div>
    </div>
  );
}
