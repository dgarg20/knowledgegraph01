# Technical Design Document (TDD) — Knowledge Graph Powered Chatbot with RAG

## 📌 Summary
We are building a **chatbot** that can answer **any user question** by combining:
- A **Knowledge Graph (Neo4j)** for structured facts and relationships.
- A **Vector Database (Qdrant locally / Pinecone in production)** for semantic search over transcripts.
- A **multi-agent pipeline** that ingests YouTube podcasts/investor pitches, transcribes them, extracts facts, and updates the KG and Vector DB.
- A **Retrieval Augmented Generation (RAG)** service that uses both KG and vector context to build grounded answers with **confidence scores**.

### Why KG?
Large Language Models (LLMs) hallucinate.  
KG ensures answers are **grounded in data** by providing:
- Explicit relationships (who prefers what, when decisions happened, what events involved whom).  
- Provenance (quotes, timestamps, video references).  
- Scores to indicate **strength of support**.

---

## 🎯 Functional Requirements

### Ingestion
- Search YouTube by query/channel/playlist.
- Download audio + captions (yt-dlp).
- Store raw assets in **MinIO** (S3-compatible).

### Transcription
- Convert audio to text with **Whisper** (local).
- Output JSONL transcripts with timestamps, speaker turns.

### NLP & Extraction
- Use **spaCy** + **LLM extractor** for:
  - Entities (people, orgs, topics, products).
  - Skills, preferences, decisions.
- Generate **embeddings** for transcript chunks (SentenceTransformers or OpenAI).
- Redact PII before embedding.

### Knowledge Graph
- Store structured facts in **Neo4j**:
  - Nodes: Person, Topic, Product, Event, Document.
  - Relationships: PREFERS, KNOWS, INVOLVES, HAS_SOURCE.
- Facts include confidence, provenance, timestamps.

### Vector Store
- Store transcript chunks in **Qdrant (local)** or **Pinecone (prod)**.
- Support semantic search with filters.

### Chatbot RAG
- Accept **any natural-language question**.
- Pipeline:
  1. **KG query**: extract structured facts related to query terms.
  2. **Vector search**: retrieve semantically similar transcript passages.
  3. **Scoring**: assign confidence score based on number/strength of supporting KG edges and similarity scores.
  4. **LLM synthesis**: build final answer using facts + passages.
- Return: **answer text + sources + score**.

### System
- Multi-agent workers (Python, asyncio) for each stage.
- Bounded concurrency (configurable limits).
- Idempotent jobs with retries and DLQ.
- Observability with Prometheus & Grafana.
- Local dev stack with Docker Compose.

---

## 🏗️ Architecture & Components

### Agents
- `agent-search` → YouTube search → enqueue ingest jobs.
- `agent-ingest` → download audio → store in MinIO.
- `agent-asr` → transcribe → JSONL transcript.
- `agent-nlp` → extract entities/facts → enqueue KG + Vector jobs.
- `agent-kg` → write facts into Neo4j.
- `agent-vector` → upsert embeddings into Qdrant/Pinecone.
- `rag-service` → chatbot API: takes user question, runs KG + vector search, calls LLM.

### Datastores
- **Neo4j** — Knowledge Graph.
- **Qdrant/Pinecone** — Vector DB.
- **MinIO** — Object storage (audio, transcripts).
- **Redis** — Job queue.
- **Postgres** — Ops metadata (optional).
- **Prometheus/Grafana** — Metrics.

---

## 📚 Libraries & Tools

| Function | Library |
|----------|---------|
| API | FastAPI |
| Queue | redis-py / aioredis |
| Download | yt-dlp |
| Transcription | openai-whisper / faster-whisper |
| NLP/NER | spaCy, presidio-analyzer |
| Embeddings | sentence-transformers / OpenAI embeddings |
| KG | neo4j Python driver |
| Vector DB | qdrant-client / pinecone-client |
| Object store | boto3 |
| LLMs | OpenAI GPT-4o / Claude 3.5 Sonnet / Ollama (dev) |
| Observability | prometheus-client, Grafana |
| Config | pydantic-settings |
| Concurrency | asyncio, tenacity |

---

## 🔄 Dataflow

```mermaid
flowchart LR
Q[User Question] --> RAG[RAG Service]
RAG --> KGQ[Query Knowledge Graph]
RAG --> VS[Query Vector DB]
KGQ --> C[Collect Facts]
VS --> P[Collect Passages]
C --> S[Scoring Engine]
P --> S
S --> LLM[LLM Synthesis]
LLM --> A[Answer + Score + Sources]
```

---

## 🗄️ Data Contracts

### Transcript JSONL
```json
{
  "video_id": "ABCD1234",
  "speaker": "Guest",
  "start": 930.2,
  "end": 948.0,
  "text": "I started coding in Java in 2011 because...",
  "seq": 42
}
```

### KG Facts
```json
{
  "s":"Alice Johnson",
  "p":"PREFERS",
  "o":"Kotlin",
  "confidence":0.86,
  "ts":930.2,
  "quote":"I prefer Kotlin..."
}
```

### Vectors
```json
{
  "id":"yt:ABCD1234#42",
  "values":[...1536 floats...],
  "metadata":{"videoId":"ABCD1234","speaker":"Guest","topics":["Java","Career"]}
}
```

### Chatbot Answer Response
```json
{
  "answer": "Alice prefers Kotlin for modern backend development...",
  "sources": ["yt:ABCD1234#930-948"],
  "score": 0.82
}
```

---

## 🧩 Knowledge Graph Schema

### Nodes
- Person {id, name, aliases[], writing_style}
- Topic {name}
- Product {name, vendor}
- Event {id, type, at, source}
- Document {id, uri, mime}

### Relationships
- Person —[:PREFERS {weight, confidence, quote, ts}]→ Topic/Product
- Person —[:KNOWS_SKILL {level, evidence_doc}]→ Topic
- Event —[:INVOLVES]→ Person/Topic/Product
- Event —[:HAS_SOURCE]→ Document

---

## 🤖 Scoring Engine

- **KG support score**: based on edge confidence + number of supporting facts.  
- **Vector support score**: cosine similarity (0–1).  
- **Final score** = weighted sum:  
  `score = 0.6 * KG_support + 0.4 * Vector_support`  
- Returned with answer for transparency.

---

## ⚙️ RAG Answering Workflow

1. Parse user query → detect entities/keywords.  
2. Query KG (Cypher) → return top facts + provenance.  
3. Embed query → search Vector DB for top chunks.  
4. Compute scores → aggregate support.  
5. Build prompt:  
   ```
   System: Answer using ONLY provided facts/passages. Cite sources.
   User: {question}
   Facts: {facts from KG}
   Passages: {top transcript chunks}
   ```
6. Call LLM (OpenAI/Claude/Ollama).  
7. Return JSON with `answer`, `sources`, `score`.

---

## 🐳 Docker Compose (Local Dev)

```yaml
version: "3.9"
services:
  redis:
    image: redis:7
    ports: ["6379:6379"]

  neo4j:
    image: neo4j:5
    environment:
      - NEO4J_AUTH=neo4j/password
    ports: ["7474:7474", "7687:7687"]

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    environment:
      - MINIO_ROOT_USER=minio
      - MINIO_ROOT_PASSWORD=minio123
    ports: ["9000:9000", "9001:9001"]

  qdrant:
    image: qdrant/qdrant:v1.8.4
    ports: ["6333:6333"]

  prometheus:
    image: prom/prometheus:latest
    ports: ["9090:9090"]

  grafana:
    image: grafana/grafana:10.4.0
    ports: ["3000:3000"]
```

---

## ✅ Conclusion
- This chatbot pipeline combines **Knowledge Graph** + **Vector DB** to ground answers in real data.  
- Users ask **any question**, and the system queries structured facts + semantic transcripts.  
- Final answers come from **LLM synthesis** with **scores** to indicate confidence.  
- The design is modular, scalable, and runs fully in **Python with Docker Compose** locally, with **Pinecone/S3/Neptune** ready for production.
