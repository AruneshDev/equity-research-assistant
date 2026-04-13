/* ===================================================================
   AgentTrace — live agent pipeline progress display.
   =================================================================== */

import type { AgentEvent, AgentStatus } from '../types';
import './AgentTrace.css';

interface Props {
  events: AgentEvent[];
  isStreaming: boolean;
}

const STATUS_ICONS: Record<AgentStatus, string> = {
  pending: '○',
  running: '◉',
  done: '✓',
  failed: '✗',
};

export function AgentTrace({ events, isStreaming }: Props) {
  if (events.length === 0 && !isStreaming) return null;

  return (
    <div className="agent-trace">
      <h3 className="agent-trace__title">
        Agent Pipeline
        {isStreaming && <span className="agent-trace__pulse" />}
      </h3>

      <div className="agent-trace__events">
        {events.map((event, i) => (
          <div
            key={i}
            className={`agent-trace__event agent-trace__event--${event.status}`}
          >
            <span className="agent-trace__icon">
              {STATUS_ICONS[event.status]}
            </span>
            <span className="agent-trace__agent">{event.agent}</span>
            <span className="agent-trace__message">{event.message}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
