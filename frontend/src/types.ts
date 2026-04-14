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

export interface KeyStatistics {
  price: number | null;
  market_cap: number | null;
  market_cap_fmt: string;
  pe_ratio: number | null;
  pb_ratio: number | null;
  ev_ebitda: number | null;
  dividend_yield: number | null;
  fifty_two_week_high: number | null;
  fifty_two_week_low: number | null;
  avg_volume: number | null;
  beta: number | null;
  sector: string;
  industry: string;
  revenue_ttm: number | null;
  eps_ttm: number | null;
}

export interface CatalystRisk {
  description: string;
  category: string;
  probability: string;
  impact: string;
}

export interface ValuationComparison {
  ticker: string;
  company_name: string;
  pe_ratio: number | null;
  pb_ratio: number | null;
  ev_ebitda: number | null;
  market_cap_fmt: string;
}

export interface MemoSection {
  heading: string;
  body: string;
  confidence: Confidence;
  sources: Source[];
  citation_indices: number[];
}

export interface PolymarketSignal {
  question: string;
  yes_price: number;
  volume_usd: number;
  end_date: string;
  divergence: number | null;
  divergence_flag: string;
}

export interface ResearchMemo {
  ticker: string;
  company_name: string;
  generated_at: string;
  provider: string;
  model: string;
  investment_thesis: string;
  summary: string;
  key_statistics: KeyStatistics | null;
  sections: MemoSection[];
  valuation_peers: ValuationComparison[];
  catalysts: CatalystRisk[];
  risks: CatalystRisk[];
  polymarket_signals: PolymarketSignal[];
  sources: Source[];
  overall_confidence: Confidence;
  methodology_note: string;
}

export interface MemoHistoryItem {
  session_id: string;
  ticker: string;
  company_name: string;
  overall_confidence: Confidence;
  created_at: string;
}

export interface EvalScores {
  citation_faithfulness: number | null;
  precision_at_k: number | null;
  latency: number | null;
  overall_confidence: number | null;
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
