/* ===================================================================
   MemoViewer — professional equity research memo with key stats,
   inline citations, peer comparison, and structured catalysts/risks.
   =================================================================== */

import { useState } from 'react';
import type { CatalystRisk, Confidence, ResearchMemo, Source } from '../types';
import { KeyStatsCard } from './KeyStatsCard';
import './MemoViewer.css';

interface Props {
  memo: ResearchMemo;
  elapsed?: number | null;
}

const CONFIDENCE_LABELS: Record<Confidence, string> = {
  high: 'High',
  medium: 'Medium',
  low: 'Low',
};

/**
 * Render body text with inline citation markers [n] as clickable superscripts.
 */
function renderBodyWithCitations(body: string, sources: Source[]) {
  const parts = body.split(/(\[\d+\])/g);
  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const idx = parseInt(match[1], 10);
      const source = sources[idx - 1];
      if (source) {
        return (
          <a
            key={i}
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="memo__citation"
            title={source.title}
          >
            [{idx}]
          </a>
        );
      }
    }
    return <span key={i}>{part}</span>;
  });
}

function formatRatio(val: number | null | undefined): string {
  if (val == null) return '—';
  return `${val.toFixed(1)}x`;
}

export function MemoViewer({ memo, elapsed }: Props) {
  const [collapsedSections, setCollapsedSections] = useState<Set<number>>(new Set());

  const toggleSection = (index: number) => {
    setCollapsedSections((prev) => {
      const next = new Set(prev);
      if (next.has(index)) {
        next.delete(index);
      } else {
        next.add(index);
      }
      return next;
    });
  };

  const handleExportPdf = () => {
    window.print();
  };

  return (
    <div className="memo">
      {/* Header */}
      <div className="memo__header">
        <div className="memo__ticker-row">
          <h2 className="memo__ticker">{memo.ticker}</h2>
          <span className={`memo__badge memo__badge--${memo.overall_confidence}`}>
            {CONFIDENCE_LABELS[memo.overall_confidence]} Confidence
          </span>
          <button className="memo__export-btn" onClick={handleExportPdf} title="Export PDF">
            Export PDF
          </button>
        </div>
        <h3 className="memo__company">{memo.company_name}</h3>
        <div className="memo__meta">
          <span>Provider: {memo.provider}</span>
          {memo.model && <span>Model: {memo.model}</span>}
          {elapsed != null && <span>Generated in {elapsed}s</span>}
          <span>{new Date(memo.generated_at).toLocaleString()}</span>
        </div>
      </div>

      {/* Key Statistics */}
      {memo.key_statistics && (
        <KeyStatsCard stats={memo.key_statistics} />
      )}

      {/* Investment Thesis */}
      {memo.investment_thesis && (
        <div className="memo__thesis">
          <h4>Investment Thesis</h4>
          <p>{memo.investment_thesis}</p>
        </div>
      )}

      {/* Executive Summary */}
      <div className="memo__summary">
        <h4>Executive Summary</h4>
        <p>{memo.summary}</p>
      </div>

      {/* Sections */}
      <div className="memo__sections">
        {memo.sections.map((section, i) => {
          const isCollapsed = collapsedSections.has(i);
          return (
            <div key={i} className="memo__section">
              <div
                className="memo__section-header memo__section-header--clickable"
                onClick={() => toggleSection(i)}
              >
                <span className="memo__section-toggle">{isCollapsed ? '+' : '-'}</span>
                <h4>{section.heading}</h4>
                <span className={`memo__badge memo__badge--${section.confidence} memo__badge--small`}>
                  {CONFIDENCE_LABELS[section.confidence]}
                </span>
              </div>
              {!isCollapsed && (
                <div className="memo__section-body">
                  {renderBodyWithCitations(section.body, memo.sources)}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Valuation Peers Table */}
      {memo.valuation_peers.length > 0 && (
        <div className="memo__peers">
          <h4 className="memo__peers-title">Peer Comparison</h4>
          <table className="memo__peers-table">
            <thead>
              <tr>
                <th>Ticker</th>
                <th>Company</th>
                <th>P/E</th>
                <th>P/B</th>
                <th>Market Cap</th>
              </tr>
            </thead>
            <tbody>
              {/* Current company row */}
              {memo.key_statistics && (
                <tr className="memo__peers-table--highlight">
                  <td><strong>{memo.ticker}</strong></td>
                  <td>{memo.company_name}</td>
                  <td>{formatRatio(memo.key_statistics.pe_ratio)}</td>
                  <td>{formatRatio(memo.key_statistics.pb_ratio)}</td>
                  <td>{memo.key_statistics.market_cap_fmt || '—'}</td>
                </tr>
              )}
              {memo.valuation_peers.map((peer) => (
                <tr key={peer.ticker}>
                  <td>{peer.ticker}</td>
                  <td>{peer.company_name}</td>
                  <td>{formatRatio(peer.pe_ratio)}</td>
                  <td>{formatRatio(peer.pb_ratio)}</td>
                  <td>{peer.market_cap_fmt || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Catalysts & Risks */}
      <div className="memo__lists">
        {memo.catalysts.length > 0 && (
          <div className="memo__list-group">
            <h4 className="memo__list-title memo__list-title--positive">Catalysts</h4>
            <ul className="memo__list">
              {memo.catalysts.map((c, i) => (
                <CatalystRiskItem key={i} item={c} />
              ))}
            </ul>
          </div>
        )}

        {memo.risks.length > 0 && (
          <div className="memo__list-group">
            <h4 className="memo__list-title memo__list-title--negative">Risks</h4>
            <ul className="memo__list">
              {memo.risks.map((r, i) => (
                <CatalystRiskItem key={i} item={r} />
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Sources */}
      {memo.sources.length > 0 && (
        <div className="memo__global-sources">
          <h4>Sources</h4>
          <ol className="memo__sources-list">
            {memo.sources.map((src, i) => (
              <li key={i}>
                <a href={src.url} target="_blank" rel="noopener noreferrer">
                  {src.title}
                </a>
                <span className="memo__source-type"> — {src.source_type}</span>
                {src.date && <span className="memo__source-date"> ({src.date})</span>}
              </li>
            ))}
          </ol>
        </div>
      )}

      {/* Methodology */}
      {memo.methodology_note && (
        <div className="memo__methodology">
          <h4>Methodology</h4>
          <p>{memo.methodology_note}</p>
        </div>
      )}
    </div>
  );
}

function CatalystRiskItem({ item }: { item: CatalystRisk }) {
  return (
    <li className="memo__cr-item">
      <div className="memo__cr-description">{item.description}</div>
      {(item.category || item.probability || item.impact) && (
        <div className="memo__cr-meta">
          {item.category && (
            <span className="memo__cr-tag">{item.category}</span>
          )}
          {item.probability && (
            <span className={`memo__cr-tag memo__cr-tag--${item.probability}`}>
              P: {item.probability}
            </span>
          )}
          {item.impact && (
            <span className={`memo__cr-tag memo__cr-tag--${item.impact}`}>
              I: {item.impact}
            </span>
          )}
        </div>
      )}
    </li>
  );
}
