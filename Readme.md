# equity-research-assistant

Multi-agent investment research workflow: SEC filings × live news → structured PM-ready memo → grounded follow-up chat — all in under 30 seconds.

Built to demonstrate: **multi-agent RAG**, **agentic systems**, **LLM-agnostic design**, **persisted chat**, and **eval-first engineering**.

---

## Demo flow

```
1. Enter ticker (e.g. NVDA) + select provider → Run
2. Live agent trace streams in real time (SSE)
3. Structured research memo appears — sections, sources, confidence scores
4. Chat panel opens automatically — ask follow-up questions grounded in the memo
5. Switch provider in the dropdown → re-run → compare quality, latency, cost
```

---

## Eval results (FinanceBench, n=150)

| Provider | Precision@5 | Citation Faithfulness | Latency | Cost/Memo |
|---|---|---|---|---|
| Claude Sonnet (Anthropic) | — | — | — | — |
| GPT-4o (OpenAI) | — | — | — | — |
| Llama 3.3 70B (Groq) | — | — | — | — |

> Run `pytest tests/evals/` to populate this table with real numbers.

---

## Architecture

```
┌─────────────────────────────────────────────┐
│  React Frontend                             │
│  ResearchPage → MemoViewer + ChatPanel      │
│  useResearch / useStream / useChat hooks    │
└───────────────┬─────────────────────────────┘
                │  POST /api/research/stream   (SSE — agent trace)
                │  POST /api/research          (REST — full memo)
                │  POST /api/chat/session      (create chat session)
                │  POST /api/chat/stream       (SSE — token stream)
                │  GET  /api/chat/{id}/history (load history)
┌───────────────▼─────────────────────────────┐
│  FastAPI Backend                            │
│  routers → services/orchestrator → agents  │
│                                             │
│  ┌─────────────────────────────────────┐   │
│  │  Agent Pipeline (Orchestrator)      │   │
│  │  FundamentalAgent  (SEC EDGAR)      │   │
│  │  NewsAgent         (NewsAPI)        │   │
│  │  SynthesisAgent    (structured memo)│   │
│  └──────────────┬──────────────────────┘   │
│                 │                           │
│  ┌──────────────▼──────────────────────┐   │
│  │  LLMProvider (swappable ABC)        │   │
│  │  AnthropicProvider | OpenAIProvider │   │
│  │  GroqProvider                       │   │
│  └─────────────────────────────────────┘   │
│                                             │
│  ┌─────────────────────────────────────┐   │
│  │  Chat Layer                         │   │
│  │  ChatAgent  (memo-grounded replies) │   │
│  │  ChatService (session + LLM)        │   │
│  │  SessionRepository (SQLite/Postgres)│   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
```

---

## Key design decisions

**LLM-agnostic by construction.**
Agents receive an `LLMProvider` interface via dependency injection. Swap Claude → GPT-4o → Groq with one env variable. Zero agent code changes. Concrete providers live in `backend/providers/` — only those files import any SDK.

**Agents are pure functions over state.**
`BaseAgent.run(state) → state`. No globals, no side effects. Fully testable with a `MockProvider` — no real API keys needed for unit tests.

**Strict layer separation.**
Routers validate input and return responses. Services orchestrate logic. Agents own LLM calls. The DB repository owns all SQL. Nothing bleeds between layers. Dependency graph is a DAG.

**Chat grounded in memo context.**
`ChatAgent` injects the full ResearchMemo as the LLM system prompt on every turn. The model is constrained to what was actually retrieved — not what it knows from training. Hallucination surface is minimized by design.

**Persistence is swap-ready.**
SQLite via `aiosqlite` for development. To switch to Postgres: change one connection string in `config.py`. All SQL is ANSI-compatible. The `SessionRepository` is the only file that touches the DB.

**Eval is first-class.**
Citation faithfulness scoring (LLM-as-judge), FinanceBench recall harness, and golden test cases ship alongside application code — not as an afterthought.

---

## API reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/api/research` | Run full pipeline, return memo |
| `POST` | `/api/research/stream` | Run pipeline, stream `AgentEvent` over SSE |
| `POST` | `/api/chat/session` | Create chat session bound to a memo |
| `POST` | `/api/chat/stream` | Send message, stream reply over SSE |
| `GET` | `/api/chat/{id}/history` | Load full conversation history |

---

## Quickstart

```bash
# 1. Clone and configure
cp .env.example .env
# Add at minimum: ANTHROPIC_API_KEY and NEWS_API_KEY

# 2. Backend
pip install -r requirements.txt
uvicorn backend.main:app --reload
# Tables created automatically on first run

# 3. Frontend
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` → enter a ticker → Run.

---

## Project structure

```
backend/
├── main.py                    # FastAPI app, lifespan, router mounts
├── config.py                  # Pydantic settings — one place, reads .env
├── routers/
│   ├── research.py            # POST /api/research + /stream
│   ├── chat.py                # POST /api/chat/session + /stream, GET history
│   └── health.py
├── agents/
│   ├── base.py                # BaseAgent ABC — run(state) → state
│   ├── orchestrator.py        # Linear pipeline, LangGraph-ready
│   ├── fundamental_agent.py   # SEC EDGAR 10-K/10-Q extraction
│   ├── news_agent.py          # NewsAPI recent articles + catalyst extraction
│   └── synthesis_agent.py     # Structured JSON memo generation
├── chat/
│   ├── chat_agent.py          # Memo-grounded conversational agent
│   └── chat_service.py        # Session lifecycle + LLM orchestration
├── providers/
│   ├── base.py                # LLMProvider ABC — complete() + stream()
│   ├── anthropic.py           # Claude implementation
│   ├── openai.py              # GPT-4o + Groq implementation
│   └── __init__.py            # get_provider() factory
├── db/
│   ├── database.py            # aiosqlite setup, init_db(), get_db()
│   └── session_repo.py        # All SQL — sessions + messages
├── models/
│   ├── schemas.py             # Core Pydantic v2 schemas (research pipeline)
│   └── chat_schemas.py        # Chat + session schemas
└── eval/
    └── faithfulness.py        # LLM-as-judge citation scorer

frontend/src/
├── api/
│   ├── client.ts              # Typed fetch wrappers + SSE (research)
│   └── chat.ts                # Typed fetch wrappers + SSE (chat)
├── hooks/
│   ├── useResearch.ts         # Memo generation state
│   ├── useStream.ts           # SSE lifecycle (agent trace)
│   └── useChat.ts             # Chat session + streaming reply state
├── components/
│   ├── AgentTrace.tsx         # Live pipeline progress display
│   ├── MemoViewer.tsx         # Structured memo, confidence badges, sources
│   ├── ChatPanel.tsx          # Conversation UI with streaming cursor
│   └── ProviderSelector.tsx   # Provider swap dropdown
└── pages/
    └── ResearchPage.tsx       # Main page — wires all components

tests/
├── unit/
│   └── test_agents.py         # Agent logic + provider contract (mock provider)
└── evals/
    ├── golden_cases.json       # FinanceBench-style Q&A pairs
    └── (test_faithfulness.py) # Citation faithfulness harness
```

---

## What makes this different from a PDF chatbot

1. **Workflow, not Q&A** — ticker in, PM-ready memo out, then grounded chat
2. **Multi-source retrieval** — SEC EDGAR filings + live news, every claim attributed with source URL
3. **Memo-grounded chat** — follow-up questions answered from retrieved evidence, not model memory
4. **Provider benchmark** — swap Claude / GPT-4o / Groq, compare quality + latency + cost in one table
5. **Eval harness** — FinanceBench precision@5 and LLM-as-judge citation faithfulness scores included
6. **Production patterns** — dependency injection, typed schemas end-to-end, SSE streaming, persisted sessions