/* ===================================================================
   useChat — chat session + streaming reply state management.
   =================================================================== */

import { useCallback, useState } from 'react';
import { createSession, streamChat } from '../api/chat';
import type { ChatMessage, Provider, ResearchMemo } from '../types';

export interface UseChatReturn {
  sessionId: string | null;
  messages: ChatMessage[];
  streamingReply: string;
  isReplying: boolean;
  error: string | null;
  initSession: (memo: ResearchMemo, provider: Provider) => Promise<void>;
  sendMessage: (text: string, provider: Provider) => Promise<void>;
}

export function useChat(): UseChatReturn {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streamingReply, setStreamingReply] = useState('');
  const [isReplying, setIsReplying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const initSession = useCallback(async (memo: ResearchMemo, provider: Provider) => {
    try {
      setError(null);
      const res = await createSession({
        ticker: memo.ticker,
        provider,
        memo_json: JSON.stringify(memo),
      });
      setSessionId(res.session_id);
      setMessages([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  const sendMessage = useCallback(
    async (text: string, provider: Provider) => {
      if (!sessionId) {
        setError('No active session');
        return;
      }

      setError(null);
      setIsReplying(true);
      setStreamingReply('');

      // Add user message immediately
      const userMsg: ChatMessage = {
        role: 'user',
        content: text,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMsg]);

      try {
        let accumulated = '';
        const fullReply = await streamChat(
          { session_id: sessionId, message: text, provider },
          (token) => {
            accumulated += token;
            setStreamingReply(accumulated);
          },
        );

        // Replace streaming text with final message
        setStreamingReply('');
        const assistantMsg: ChatMessage = {
          role: 'assistant',
          content: fullReply,
          timestamp: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, assistantMsg]);
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      } finally {
        setIsReplying(false);
      }
    },
    [sessionId],
  );

  return {
    sessionId,
    messages,
    streamingReply,
    isReplying,
    error,
    initSession,
    sendMessage,
  };
}
