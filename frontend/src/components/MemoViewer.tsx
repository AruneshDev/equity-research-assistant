/* ===================================================================
   MemoViewer — structured memo with sections, confidence badges, sources.
   =================================================================== */

import type { Confidence, ResearchMemo } from '../types';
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

export function MemoViewer({ memo, elapsed }: Props) {
  return (
    <div className="memo">
      {/* Header */}
      <div className="memo__header">
        <div className="memo__ticker-row">
          <h2 className="memo__ticker">{memo.ticker}</h2>
          <span className={`memo__badge memo__badge--${memo.overall_confidence}`}>
            {CONFIDENCE_LABELS[memo.overall_confidence]} Confidence
          </span>
        </div>
        <h3 className="memo__company">{memo.company_name}</h3>
        <div className="memo__meta">
          <span>Provider: {memo.provider}</span>
          {memo.model && <span>Model: {memo.model}</span>}
          {elapsed != null && <span>Generated in {elapsed}s</span>}
          <span>{new Date(memo.generated_at).toLocaleString()}</span>
        </div>
      </div>

      {/* Executive Summary */}
      <div className="memo__summary">
        <h4>Executive Summary</h4>
        <p>{memo.summary}</p>
      </div>

      {/* Sections */}
      <div className="memo__sections">
        {memo.sections.map((section, i) => (
          <div key={i} className="memo__section">
            <div className="memo__section-header">
              <h4>{section.heading}</h4>
              <span className={`memo__badge memo__badge--${section.confidence} memo__badge--small`}>
                {CONFIDENCE_LABELS[section.confidence]}
              </span>
            </div>
            <p className="memo__section-body">{section.body}</p>
            {section.sources.length > 0 && (
              <div className="memo__sources">
                {section.sources.map((source, j) => (
                  <a
                    key={j}
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="memo__source"
                  >
                    {source.source_type}: {source.title}
                  </a>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Catalysts & Risks */}
      <div className="memo__lists">
        {memo.catalysts.length > 0 && (
          <div className="memo__list-group">
            <h4 className="memo__list-title memo__list-title--positive">
              Catalysts
            </h4>
            <ul className="memo__list">
              {memo.catalysts.map((c, i) => (
                <li key={i}>{c}</li>
              ))}
            </ul>
          </div>
        )}

        {memo.risks.length > 0 && (
          <div className="memo__list-group">
            <h4 className="memo__list-title memo__list-title--negative">
              Risks
            </h4>
            <ul className="memo__list">
              {memo.risks.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
