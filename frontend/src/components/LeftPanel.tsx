/* ===================================================================
   LeftPanel — V2: 220px, pipeline trace + history with clear.
   Search inputs moved to Topbar.
   =================================================================== */

import type { AgentEvent, AgentStatus, Confidence, MemoHistoryItem } from '../types';
import './LeftPanel.css';

interface Props {
  events: AgentEvent[];
  isLoading: boolean;
  elapsed: number | null;
  history: MemoHistoryItem[];
  activeSessionId?: string;
  onSelectHistory: (sessionId: string) => void;
  onClearHistory: () => void;
}

const AGENTS = ['MarketDataAgent', 'FundamentalAgent', 'NewsAgent', 'MarketOddsAgent', 'SynthesisAgent'];

const CONFIDENCE_COLORS: Record<Confidence, string> = {
  high: 'var(--color-success)',
  medium: 'var(--color-warning)',
  low: 'var(--color-danger)',
};

function getAgentStatus(agentName: string, events: AgentEvent[]): { status: AgentStatus; time: string } {
  const agentEvents = events.filter((e) => e.agent === agentName);
  const lastEvent = agentEvents[agentEvents.length - 1];
  if (!lastEvent) return { status: 'pending', time: '' };

  // Calculate timing from first running to last done/failed
  const runEvent = agentEvents.find((e) => e.status === 'running');
  const endEvent = agentEvents.find((e) => e.status === 'done' || e.status === 'failed');
  let time = '';
  if (runEvent && endEvent) {
    const diff = (new Date(endEvent.timestamp).getTime() - new Date(runEvent.timestamp).getTime()) / 1000;
    time = `${diff.toFixed(1)}s`;
  }

  return { status: lastEvent.status, time };
}

function getDotColor(status: AgentStatus): string {
  if (status === 'done') return 'var(--color-success)';
  if (status === 'running') return 'var(--color-warning)';
  if (status === 'failed') return 'var(--color-danger)';
  return 'var(--color-text-muted)';
}

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  const now = new Date();
  const isToday = d.toDateString() === now.toDateString();
  if (isToday) return 'Today';
  const yesterday = new Date(now);
  yesterday.setDate(yesterday.getDate() - 1);
  if (d.toDateString() === yesterday.toDateString()) return 'Yesterday';
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

export function LeftPanel({
  events, isLoading, elapsed, history, activeSessionId, onSelectHistory, onClearHistory,
}: Props) {
  const agentStatuses = AGENTS.map((name) => ({ name, ...getAgentStatus(name, events) }));
  const showPipeline = events.length > 0 || isLoading;
  const totalArticles = events.find(e => e.agent === 'NewsAgent' && e.status === 'done')?.message.match(/(\d+) articles/)?.[1] || '0';

  return (
    <aside className="left-panel">
      {/* Pipeline */}
      <div className="left-panel__pipeline">
        <div className="left-panel__label">Pipeline</div>

        {showPipeline && (
          <>
            {/* Horizontal dot-line track */}
            <div className="left-panel__track">
              {agentStatuses.map((a, i) => (
                <div key={a.name} className="left-panel__track-segment">
                  <div
                    className={`left-panel__track-dot ${a.status === 'running' ? 'left-panel__track-dot--active' : ''}`}
                    style={{ background: getDotColor(a.status) }}
                  />
                  {i < agentStatuses.length - 1 && <div className="left-panel__track-line" />}
                </div>
              ))}
            </div>

            {/* Step rows */}
            {agentStatuses.map((a) => (
              <div key={a.name} className="left-panel__step">
                <div className="left-panel__step-dot" style={{ background: getDotColor(a.status) }} />
                <span className={`left-panel__step-name ${a.status === 'done' || a.status === 'running' ? 'left-panel__step-name--active' : ''}`}>
                  {a.name}
                </span>
                <span className="left-panel__step-time">{a.time}</span>
              </div>
            ))}

            {/* Summary */}
            {!isLoading && elapsed != null && (
              <div className="left-panel__summary">
                Done in <strong>{elapsed}s</strong> &middot; 5 agents &middot; {totalArticles} articles
              </div>
            )}
          </>
        )}

        {!showPipeline && (
          <div className="left-panel__empty">Enter a ticker and click Run</div>
        )}
      </div>

      {/* History */}
      <div className="left-panel__history-header">
        <span>Recent Memos</span>
        {history.length > 0 && (
          <button className="left-panel__clear-btn" onClick={onClearHistory}>Clear</button>
        )}
      </div>
      <div className="left-panel__history">
        {history.length === 0 && (
          <div className="left-panel__empty">No history yet</div>
        )}
        {history.map((item) => (
          <button
            key={item.session_id}
            className={`left-panel__history-item ${activeSessionId === item.session_id ? 'left-panel__history-item--active' : ''}`}
            onClick={() => onSelectHistory(item.session_id)}
          >
            <div style={{ flex: 1 }}>
              <div className="left-panel__h-ticker">{item.ticker}</div>
              <div className="left-panel__h-meta">{item.company_name} &middot; {formatDate(item.created_at)}</div>
            </div>
            <span className="left-panel__h-conf" style={{ color: CONFIDENCE_COLORS[item.overall_confidence] }}>
              {item.overall_confidence === 'high' ? '0.9' : item.overall_confidence === 'medium' ? '0.7' : '0.4'}
            </span>
          </button>
        ))}
      </div>
    </aside>
  );
}
