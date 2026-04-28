# MediSync — Real-Time Clinical Trial Intelligence System

**8 specialized AI agents | LlamaIndex RAG | MCP Connectors | Stateful Memory**

---

## Folder Structure

```
medisync/
├── main.py                        # Entry point — run this
├── api.py                         # FastAPI REST server
├── requirements.txt               # All dependencies
├── .env.example                   # Copy to .env and fill API keys
│
├── config/
│   └── settings.py                # All config from .env
│
├── agents/
│   ├── base_agent.py              # Base class for all agents (ReAct loop)
│   ├── all_agents.py              # Agents 1-7 (Eligibility, AE, Protocol, etc.)
│   └── orchestrator.py            # Agent 8 — brain, routes to others
│
├── rag/
│   └── rag_engine.py              # HyDE + RAPTOR + Sentence-Window + Cohere reranker
│
├── memory/
│   └── patient_memory.py          # Redis stateful memory per patient
│
├── mcp_connectors/
│   └── connectors.py              # FHIR, PubMed, FDA, ClinicalTrials.gov
│
└── tests/
    └── test_agents.py             # pytest tests
```

---

## Setup & Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API keys
```bash
cp .env.example .env
# Edit .env and add:
# GROQ_API_KEY=your_key

# PINECONE_API_KEY=your_key (optional)
```

### 3. Start Redis (for stateful memory)
```bash
docker run -d -p 6379:6379 redis:alpine
# OR: brew install redis && redis-server (Mac)
# OR: sudo apt install redis-server && redis-server (Linux)
```

### 4. Run demo (no full API keys needed)
```bash
cd medisync
python main.py demo
```

### 5. Run API server
```bash
python main.py api
# Swagger UI: http://localhost:8000/docs
```

### 6. Run tests
```bash
pytest tests/ -v
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/query` | Ask any question about a patient |
| POST | `/adverse-event-check` | Check lab results for adverse events |
| GET | `/patient/{id}/history` | Get patient memory state |
| GET | `/health` | Health check |

### Example API call
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Is patient P07 safe to continue the trial?",
    "patient_id": "P07",
    "context": {
      "lab_results": [
        {"test_name": "creatinine", "value": 2.4, "unit": "mg/dL", "date": "2024-01-12"}
      ]
    }
  }'
```

---

## Agent Overview

| Agent | Input | Output |
|-------|-------|--------|
| Eligibility | patient_id + trial_id | Match score + reason |
| Adverse Event | patient_id + labs | Alert + severity + FDA match |
| Protocol Guardian | patient_id + visit_log | Deviation flags |
| Literature | query string | PubMed papers + synthesis |
| Regulatory | patient_id + event_type | FDA deadline + form required |
| Site Coordinator | patient_id + day | Visit plan + checklist |
| Data Quality | patient_id + CRF | Missing fields + imputed values |
| Orchestrator | query + patient_id | Synthesized final answer |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | Claude 3.5 Sonnet (Anthropic) |
| RAG Framework | LlamaIndex |
| RAG Strategy 1 | HyDE (eligibility) |
| RAG Strategy 2 | RAPTOR tree (literature) |
| RAG Strategy 3 | Sentence-window (protocol) |
| Reranker | Cohere rerank-english-v3.0 |
| Vector Store | Pinecone / in-memory fallback |
| Memory | Redis + LlamaIndex ChatMemoryBuffer |
| Agent Loop | ReAct (Reason + Act) |
| Event Bus | Kafka / logging fallback |
| Data Source 1 | FHIR R4 (hospital EHR) |
| Data Source 2 | PubMed API |
| Data Source 3 | FDA OpenFDA API |
| Data Source 4 | ClinicalTrials.gov API v2 |
| API Server | FastAPI + Uvicorn |

## Architecture Overview

MediSync uses a multi-agent system built on LlamaIndex + Claude:

- **Orchestrator Agent** receives the query and routes it to the right specialist
- **7 Specialist Agents** (Eligibility, Adverse Event, Protocol, Literature, Regulatory, Site Coordinator, Data Quality)
- **RAG Engine** uses HyDE, RAPTOR, and Sentence-Window strategies with Cohere reranking
- **MCP Connectors** pull live data from FHIR, PubMed, FDA, and ClinicalTrials.gov
- **Redis Memory** stores per-patient session state across agent calls
- **Event Bus** (Kafka / local fallback) broadcasts alerts and deviations

## Concepts Implemented

| Concept | Where |
|---------|-------|
| MCP (Model Context Protocol) | `mcp_connectors/connectors.py` |
| RAG (HyDE + RAPTOR + Sentence-Window) | `rag/rag_engine.py` |
| Agentic Framework (ReAct loop) | `agents/base_agent.py` |
| Multi-Agent System | `agents/all_agents.py` + `agents/orchestrator.py` |
| Guardrails (threshold validation) | `agents/all_agents.py` → `AdverseEventAgent.CRITICAL_THRESHOLDS` |
| Observability (structured logging) | `utils/logger.py`, `utils/event_bus.py` |
| Stateful Memory | `memory/patient_memory.py` (Redis-backed) |

## Running Tests

```bash
pytest tests/ -v
```

Tests cover: Patient Memory, FHIR/FDA/PubMed/ClinicalTrials connectors, Event Bus, Sample Data integrity, and Adverse Event threshold detection.