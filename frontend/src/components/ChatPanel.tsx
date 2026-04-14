/* ===================================================================
   ChatPanel — conversation UI with streaming cursor.
   =================================================================== */

import { useEffect, useRef, useState } from 'react';
import type { ChatMessage, Provider, ResearchMemo } from '../types';
import { useChat } from '../hooks/useChat';
import './ChatPanel.css';

interface Props {
  memo: ResearchMemo;
  provider: Provider;
}

export function ChatPanel({ memo, provider }: Props) {
  const {
    sessionId,
    messages,
    streamingReply,
    isReplying,
    error,
    initSession,
    sendMessage,
  } = useChat();
  const [input, setInput] = useState('');
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Create session when the panel mounts
  useEffect(() => {
    initSession(memo, provider);
  }, [memo, provider, initSession]);

  // Auto-scroll to bottom
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, streamingReply]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || isReplying) return;
    setInput('');
    sendMessage(text, provider);
  };

  return (
    <div className="chat-panel">
      <div className="chat-panel__header">
        <h3>Chat</h3>
        <span className="chat-panel__session">
          {sessionId ? `Session: ${sessionId.slice(0, 8)}…` : 'Connecting…'}
        </span>
      </div>

      <div className="chat-panel__messages" ref={scrollRef}>
        {messages.length === 0 && !streamingReply && (
          <div className="chat-panel__empty">
            Ask follow-up questions about the research memo.
            <br />
            Answers are grounded in the retrieved evidence.
          </div>
        )}

        {messages.map((msg, i) => (
          <MessageBubble key={i} message={msg} />
        ))}

        {streamingReply && (
          <div className="chat-panel__bubble chat-panel__bubble--assistant">
            <div className="chat-panel__role">Assistant</div>
            <div className="chat-panel__content">
              {streamingReply.includes('*Searching the web...*') && (
                <div className="chat-panel__searching">
                  <span className="chat-panel__searching-icon">&#x1F50D;</span>
                  Searching the web...
                </div>
              )}
              {renderMarkdown(streamingReply)}
              <span className="chat-panel__cursor" />
            </div>
          </div>
        )}

        {error && (
          <div className="chat-panel__error">Error: {error}</div>
        )}
      </div>

      <form className="chat-panel__input-row" onSubmit={handleSubmit}>
        <input
          ref={inputRef}
          className="chat-panel__input"
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about the research memo…"
          disabled={isReplying || !sessionId}
        />
        <button
          className="chat-panel__send"
          type="submit"
          disabled={isReplying || !input.trim() || !sessionId}
        >
          Send
        </button>
      </form>
    </div>
  );
}

/**
 * Simple markdown renderer for bold, italic, links, and lists.
 */
function renderMarkdown(text: string) {
  // Split into lines for list handling
  return text.split('\n').map((line, i) => {
    // Bold
    let rendered = line.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    // Italic (single *)
    rendered = rendered.replace(/\*(.+?)\*/g, '<em>$1</em>');
    // Links
    rendered = rendered.replace(
      /\[([^\]]+)\]\(([^)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
    );

    // List items
    if (line.trim().startsWith('- ') || line.trim().startsWith('* ')) {
      const content = line.trim().slice(2);
      return (
        <div key={i} className="chat-panel__list-item" dangerouslySetInnerHTML={{ __html: content }} />
      );
    }

    return (
      <span key={i}>
        <span dangerouslySetInnerHTML={{ __html: rendered }} />
        {i < text.split('\n').length - 1 && <br />}
      </span>
    );
  });
}

function MessageBubble({ message }: { message: ChatMessage }) {
  return (
    <div className={`chat-panel__bubble chat-panel__bubble--${message.role}`}>
      <div className="chat-panel__role">
        {message.role === 'user' ? 'You' : 'Assistant'}
      </div>
      <div className="chat-panel__content">
        {message.role === 'assistant' ? renderMarkdown(message.content) : message.content}
      </div>
    </div>
  );
}
