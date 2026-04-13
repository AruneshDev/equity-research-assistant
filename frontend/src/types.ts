/* ===================================================================
   TypeScript types — mirror backend Pydantic schemas exactly.
   =================================================================== */

// --- Enums ---

export type AgentStatus = 'pending' | 'running' | 'done' | 'failed';
export type Confidence = 'high' | 'medium' | 'low';
export type Provider = 'anthropic' | 'openai' | 'groq' | 'bedrock';
export type Role = 'user' | 'assistant' | 'system';

// --- Research pipeline ---

export interface AgentEvent {
  agent: string;
  status: AgentStatus;
  message: string;
  timestamp: string;
  data?: Record<string, unknown>;
}

export interface Source {
  title: string;
  url: string;
  source_type: string;
  date?: string;
}

export interface MemoSection {
  heading: string;
  body: string;
  confidence: Confidence;
  sources: Source[];
}

export interface ResearchMemo {
  ticker: string;
  company_name: string;
  generated_at: string;
  provider: string;
  model: string;
  summary: string;
  sections: MemoSection[];
  catalysts: string[];
  risks: string[];
  overall_confidence: Confidence;
}

export interface ResearchRequest {
  ticker: string;
  provider: string;
}

export interface ResearchResponse {
  memo: ResearchMemo;
  elapsed_seconds: number;
}

// --- Chat ---

export interface ChatMessage {
  role: Role;
  content: string;
  timestamp: string;
}

export interface CreateSessionRequest {
  ticker: string;
  provider: string;
  memo_json: string;
}

export interface CreateSessionResponse {
  session_id: string;
}

export interface ChatRequest {
  session_id: string;
  message: string;
  provider: string;
}

export interface ChatStreamEvent {
  event: 'token' | 'done' | 'error';
  content: string;
}

export interface ChatHistoryResponse {
  session_id: string;
  ticker: string;
  messages: ChatMessage[];
}
