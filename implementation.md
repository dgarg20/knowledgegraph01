# Implementation Plan - Knowledge Graph Powered RAG Chatbot

**Project**: YouTube Podcast Knowledge Graph + RAG Chatbot
**Document Version**: 1.0
**Last Updated**: 2025-10-04
**Status**: Planning Complete - Ready for Implementation

---

## Executive Summary

This document outlines the phased implementation plan for building a Knowledge Graph-powered chatbot that answers user questions by combining structured facts from Neo4j with semantic search over podcast transcripts. The system ingests YouTube content, transcribes audio, extracts entities/relationships, and provides grounded answers with confidence scores.

**Key Technologies**: Python, FastAPI, Neo4j, Qdrant, Whisper, spaCy, OpenAI/Claude, Docker

---

## 📋 Table of Contents

1. [Phase 1: Infrastructure & Foundation](#phase-1-infrastructure--foundation)
2. [Phase 2: Ingestion Pipeline](#phase-2-ingestion-pipeline)
3. [Phase 3: Transcription & NLP](#phase-3-transcription--nlp)
4. [Phase 4: Knowledge Storage](#phase-4-knowledge-storage)
5. [Phase 5: RAG Service](#phase-5-rag-service)
6. [Phase 6: Orchestration & Reliability](#phase-6-orchestration--reliability)
7. [Phase 7: Documentation & Polish](#phase-7-documentation--polish)
8. [Implementation Timeline](#implementation-timeline)
9. [Success Metrics](#success-metrics)

---

## Phase 1: Infrastructure & Foundation

**Duration**: Week 1 (5-7 days)
**Goal**: Establish core infrastructure, project structure, and development environment

### 1.1 Docker Infrastructure Update

**Current State**: docker-compose.yml contains Java-based services (MySQL, Kafka, HBase, LocalStack, Elasticsearch)
**Required State**: Python-based services aligned with TDD

#### Tasks:
- [ ] **Remove obsolete services**:
  - MySQL, Kafka, Zookeeper, HBase, LocalStack, Elasticsearch, Kafka-UI

- [ ] **Update docker-compose.yml** with TDD-specified services:
  ```yaml
  services:
    redis:          # Job queue
    neo4j:          # Knowledge Graph (already present - update config)
    minio:          # Object storage for audio/transcripts
    qdrant:         # Vector database
    prometheus:     # Metrics
    grafana:        # Dashboards
  ```

- [ ] **Configure Neo4j**:
  - Add APOC plugin for advanced queries
  - Set memory limits (heap: 1G, pagecache: 512m)
  - Enable import/export for development

- [ ] **Add MinIO service**:
  - Expose ports: 9000 (API), 9001 (Console)
  - Set credentials: `minio/minio123`
  - Configure health checks

- [ ] **Add Qdrant service**:
  - Use `qdrant/qdrant:v1.8.4`
  - Expose port 6333
  - Add persistent volume

- [ ] **Configure Prometheus + Grafana**:
  - Create prometheus.yml config
  - Set up Grafana data source
  - Add network and volume mounts

#### Deliverables:
- ✅ Updated `docker-compose.yml`
- ✅ All services start successfully with `docker-compose up`
- ✅ Health checks pass for all services

---

### 1.2 Python Project Structure

#### Tasks:
- [ ] **Create project directory structure**:
  ```
  knowledgegraph01/
  ├── src/
  │   ├── agents/
  │   │   ├── __init__.py
  │   │   ├── search.py       # agent-search
  │   │   ├── ingest.py       # agent-ingest
  │   │   ├── asr.py          # agent-asr (transcription)
  │   │   ├── nlp.py          # agent-nlp (extraction)
  │   │   ├── kg.py           # agent-kg (KG writer)
  │   │   └── vector.py       # agent-vector (vector writer)
  │   ├── services/
  │   │   ├── __init__.py
  │   │   ├── rag_service.py  # Main RAG API
  │   │   ├── scoring.py      # Confidence scoring engine
  │   │   └── llm.py          # LLM integration
  │   ├── shared/
  │   │   ├── __init__.py
  │   │   ├── models.py       # Pydantic data models
  │   │   ├── config.py       # Configuration management
  │   │   ├── queue.py        # Redis queue utilities
  │   │   ├── storage.py      # MinIO utilities
  │   │   └── observability.py # Prometheus metrics
  │   └── main.py             # FastAPI app entry point
  ├── tests/
  │   ├── unit/
  │   ├── integration/
  │   └── fixtures/
  ├── config/
  │   ├── prometheus.yml
  │   └── grafana/
  ├── docker-compose.yml
  ├── requirements.txt
  ├── .env.example
  └── README.md
  ```

- [ ] **Create requirements.txt** with dependencies:
  ```
  # API & Web
  fastapi==0.109.0
  uvicorn[standard]==0.27.0
  pydantic==2.5.3
  pydantic-settings==2.1.0

  # Data Processing
  yt-dlp==2024.1.1
  openai-whisper==20231117
  faster-whisper==0.10.0  # Alternative for production

  # NLP & Embeddings
  spacy==3.7.2
  en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.7.0/en_core_web_sm-3.7.0-py3-none-any.whl
  presidio-analyzer==2.2.33
  sentence-transformers==2.2.2

  # Databases & Storage
  neo4j==5.16.0
  qdrant-client==1.7.3
  redis[asyncio]==5.0.1
  boto3==1.34.14  # For MinIO S3 API

  # LLMs
  openai==1.10.0
  anthropic==0.8.1

  # Observability
  prometheus-client==0.19.0
  structlog==24.1.0

  # Utilities
  asyncio
  tenacity==8.2.3
  httpx==0.26.0
  python-dotenv==1.0.0
  ```

- [ ] **Create .env.example**:
  ```env
  # Redis
  REDIS_HOST=localhost
  REDIS_PORT=6379

  # Neo4j
  NEO4J_URI=bolt://localhost:7687
  NEO4J_USER=neo4j
  NEO4J_PASSWORD=test12345

  # MinIO
  MINIO_ENDPOINT=localhost:9000
  MINIO_ACCESS_KEY=minio
  MINIO_SECRET_KEY=minio123
  MINIO_BUCKET=kg-assets

  # Qdrant
  QDRANT_HOST=localhost
  QDRANT_PORT=6333
  QDRANT_COLLECTION=transcripts

  # LLM
  OPENAI_API_KEY=sk-...
  ANTHROPIC_API_KEY=sk-ant-...
  LLM_PROVIDER=openai  # openai | anthropic | ollama

  # Concurrency
  MAX_WORKERS=4
  BATCH_SIZE=10
  ```

#### Deliverables:
- ✅ Complete directory structure
- ✅ `requirements.txt` with all dependencies
- ✅ `.env.example` template

---

### 1.3 Core Models & Configuration

#### Tasks:
- [ ] **Define Pydantic models** in `src/shared/models.py`:
  ```python
  from pydantic import BaseModel, Field
  from typing import List, Optional

  class TranscriptSegment(BaseModel):
      video_id: str
      speaker: str
      start: float
      end: float
      text: str
      seq: int

  class KGFact(BaseModel):
      s: str  # subject
      p: str  # predicate
      o: str  # object
      confidence: float = Field(ge=0.0, le=1.0)
      ts: float  # timestamp
      quote: str
      source_video: str

  class VectorPayload(BaseModel):
      id: str
      values: List[float]
      metadata: dict

  class ChatbotRequest(BaseModel):
      question: str
      max_results: int = 10

  class ChatbotResponse(BaseModel):
      answer: str
      sources: List[str]
      score: float
      kg_facts: Optional[List[dict]] = None
      vector_passages: Optional[List[dict]] = None
  ```

- [ ] **Create configuration** in `src/shared/config.py`:
  ```python
  from pydantic_settings import BaseSettings, SettingsConfigDict

  class Settings(BaseSettings):
      # Redis
      redis_host: str = "localhost"
      redis_port: int = 6379

      # Neo4j
      neo4j_uri: str = "bolt://localhost:7687"
      neo4j_user: str = "neo4j"
      neo4j_password: str = "test12345"

      # MinIO
      minio_endpoint: str = "localhost:9000"
      minio_access_key: str = "minio"
      minio_secret_key: str = "minio123"
      minio_bucket: str = "kg-assets"

      # Qdrant
      qdrant_host: str = "localhost"
      qdrant_port: int = 6333
      qdrant_collection: str = "transcripts"

      # LLM
      openai_api_key: str = ""
      anthropic_api_key: str = ""
      llm_provider: str = "openai"

      # Concurrency
      max_workers: int = 4
      batch_size: int = 10

      model_config = SettingsConfigDict(env_file=".env")

  settings = Settings()
  ```

- [ ] **Set up logging** in `src/shared/observability.py`:
  ```python
  import structlog
  from prometheus_client import Counter, Histogram, Gauge

  # Configure structured logging
  structlog.configure(
      processors=[
          structlog.stdlib.add_log_level,
          structlog.processors.TimeStamper(fmt="iso"),
          structlog.processors.JSONRenderer()
      ]
  )

  logger = structlog.get_logger()

  # Prometheus metrics
  job_duration = Histogram('job_duration_seconds', 'Job duration', ['agent', 'status'])
  job_count = Counter('job_total', 'Total jobs', ['agent', 'status'])
  queue_size = Gauge('queue_size', 'Queue size', ['queue_name'])
  ```

#### Deliverables:
- ✅ Complete data models in `models.py`
- ✅ Configuration management in `config.py`
- ✅ Logging and metrics setup in `observability.py`

---

### 1.4 Knowledge Graph Schema Design

#### Tasks:
- [ ] **Define Neo4j schema** (documented here, implemented in Phase 4):

  **Node Types**:
  ```cypher
  // Person node
  CREATE CONSTRAINT person_id IF NOT EXISTS FOR (p:Person) REQUIRE p.id IS UNIQUE;
  (:Person {
    id: "alice-johnson",
    name: "Alice Johnson",
    aliases: ["Alice J.", "AJ"],
    writing_style: "technical, concise"
  })

  // Topic node
  CREATE CONSTRAINT topic_name IF NOT EXISTS FOR (t:Topic) REQUIRE t.name IS UNIQUE;
  (:Topic {name: "Kotlin"})

  // Product node
  CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE;
  (:Product {
    id: "intellij-idea",
    name: "IntelliJ IDEA",
    vendor: "JetBrains"
  })

  // Event node
  CREATE CONSTRAINT event_id IF NOT EXISTS FOR (e:Event) REQUIRE e.id IS UNIQUE;
  (:Event {
    id: "evt-001",
    type: "conference_talk",
    at: "2024-03-15T10:00:00Z",
    source: "yt:ABCD1234"
  })

  // Document node
  CREATE CONSTRAINT doc_id IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE;
  (:Document {
    id: "yt:ABCD1234",
    uri: "https://youtube.com/watch?v=ABCD1234",
    mime: "video/mp4",
    title: "Kotlin in Production"
  })
  ```

  **Relationship Types**:
  ```cypher
  // Person preferences
  (:Person)-[:PREFERS {
    weight: 0.9,
    confidence: 0.86,
    quote: "I prefer Kotlin for...",
    ts: 930.2,
    video_id: "ABCD1234"
  }]->(:Topic|Product)

  // Skills
  (:Person)-[:KNOWS_SKILL {
    level: "expert",
    evidence_doc: "yt:ABCD1234",
    first_mentioned: "2024-03-15"
  }]->(:Topic)

  // Event relationships
  (:Event)-[:INVOLVES]->(:Person|Topic|Product)
  (:Event)-[:HAS_SOURCE]->(:Document)

  // Temporal relationships
  (:Person)-[:MENTIONED_AT {
    timestamp: 930.2,
    context: "discussion about frameworks"
  }]->(:Document)
  ```

- [ ] **Create schema initialization script** `scripts/init_neo4j_schema.py`:
  ```python
  from neo4j import GraphDatabase
  from src.shared.config import settings

  def init_schema():
      driver = GraphDatabase.driver(
          settings.neo4j_uri,
          auth=(settings.neo4j_user, settings.neo4j_password)
      )

      with driver.session() as session:
          # Create constraints
          constraints = [
              "CREATE CONSTRAINT person_id IF NOT EXISTS FOR (p:Person) REQUIRE p.id IS UNIQUE",
              "CREATE CONSTRAINT topic_name IF NOT EXISTS FOR (t:Topic) REQUIRE t.name IS UNIQUE",
              "CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE",
              "CREATE CONSTRAINT event_id IF NOT EXISTS FOR (e:Event) REQUIRE e.id IS UNIQUE",
              "CREATE CONSTRAINT doc_id IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE",
          ]

          for constraint in constraints:
              session.run(constraint)

      driver.close()

  if __name__ == "__main__":
      init_schema()
  ```

#### Deliverables:
- ✅ Knowledge Graph schema documentation
- ✅ Neo4j constraint and index definitions
- ✅ Schema initialization script

---

## Phase 2: Ingestion Pipeline

**Duration**: Week 2-3 (10-14 days)
**Goal**: Build agents to discover, download, and store YouTube content

### 2.1 Agent-Search: YouTube Discovery

**Purpose**: Search YouTube and enqueue download jobs

#### Tasks:
- [ ] **Implement YouTube search** in `src/agents/search.py`:
  ```python
  import yt_dlp
  from src.shared.queue import enqueue_job
  from src.shared.observability import logger

  async def search_youtube(query: str, max_results: int = 50):
      """Search YouTube and enqueue ingest jobs."""
      ydl_opts = {
          'quiet': True,
          'extract_flat': True,
          'force_generic_extractor': True
      }

      with yt_dlp.YoutubeDL(ydl_opts) as ydl:
          result = ydl.extract_info(f"ytsearch{max_results}:{query}", download=False)

          for entry in result['entries']:
              video_id = entry['id']
              await enqueue_job('ingest', {
                  'video_id': video_id,
                  'url': entry['url'],
                  'title': entry['title']
              })
              logger.info("enqueued_ingest_job", video_id=video_id)
  ```

- [ ] **Add channel/playlist support**:
  ```python
  async def search_channel(channel_url: str):
      """Extract all videos from a channel."""
      # Implementation using yt-dlp
      pass

  async def search_playlist(playlist_url: str):
      """Extract all videos from a playlist."""
      # Implementation using yt-dlp
      pass
  ```

- [ ] **Create CLI interface**:
  ```bash
  python -m src.agents.search --query "startup founder interviews" --max 100
  python -m src.agents.search --channel "@lexfridman"
  python -m src.agents.search --playlist "PLqUTDN_I2c1K23RL2F3"
  ```

#### Deliverables:
- ✅ `src/agents/search.py` with YouTube search
- ✅ Redis job enqueuing
- ✅ CLI interface for manual searches

---

### 2.2 Agent-Ingest: Download & Storage

**Purpose**: Download audio/captions and upload to MinIO

#### Tasks:
- [ ] **Implement MinIO client** in `src/shared/storage.py`:
  ```python
  import boto3
  from botocore.client import Config
  from src.shared.config import settings

  class MinIOClient:
      def __init__(self):
          self.client = boto3.client(
              's3',
              endpoint_url=f"http://{settings.minio_endpoint}",
              aws_access_key_id=settings.minio_access_key,
              aws_secret_access_key=settings.minio_secret_key,
              config=Config(signature_version='s3v4')
          )
          self._ensure_bucket()

      def _ensure_bucket(self):
          try:
              self.client.head_bucket(Bucket=settings.minio_bucket)
          except:
              self.client.create_bucket(Bucket=settings.minio_bucket)

      def upload_file(self, local_path: str, object_key: str):
          self.client.upload_file(local_path, settings.minio_bucket, object_key)

      def download_file(self, object_key: str, local_path: str):
          self.client.download_file(settings.minio_bucket, object_key, local_path)
  ```

- [ ] **Implement download logic** in `src/agents/ingest.py`:
  ```python
  import yt_dlp
  from pathlib import Path
  from src.shared.storage import MinIOClient
  from src.shared.queue import enqueue_job
  from src.shared.observability import logger, job_duration

  async def ingest_video(job_data: dict):
      """Download audio and upload to MinIO."""
      video_id = job_data['video_id']
      url = job_data['url']

      with job_duration.labels(agent='ingest', status='running').time():
          # Download audio
          output_path = f"/tmp/{video_id}.m4a"
          ydl_opts = {
              'format': 'bestaudio/best',
              'outtmpl': output_path,
              'postprocessors': [{
                  'key': 'FFmpegExtractAudio',
                  'preferredcodec': 'm4a',
              }]
          }

          with yt_dlp.YoutubeDL(ydl_opts) as ydl:
              ydl.download([url])

          # Upload to MinIO
          storage = MinIOClient()
          object_key = f"audio/{video_id}.m4a"
          storage.upload_file(output_path, object_key)

          # Enqueue transcription job
          await enqueue_job('asr', {
              'video_id': video_id,
              'audio_key': object_key
          })

          logger.info("ingestion_complete", video_id=video_id)
  ```

- [ ] **Add retry logic with tenacity**:
  ```python
  from tenacity import retry, stop_after_attempt, wait_exponential

  @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
  async def ingest_video_with_retry(job_data: dict):
      await ingest_video(job_data)
  ```

#### Deliverables:
- ✅ `src/shared/storage.py` with MinIO client
- ✅ `src/agents/ingest.py` with download logic
- ✅ Retry mechanism with tenacity
- ✅ Job enqueuing to ASR agent

---

### 2.3 Redis Queue Management

**Purpose**: Reliable job queueing with DLQ

#### Tasks:
- [ ] **Implement queue utilities** in `src/shared/queue.py`:
  ```python
  import redis.asyncio as redis
  import json
  from typing import Dict, Any
  from src.shared.config import settings

  redis_client = redis.Redis(
      host=settings.redis_host,
      port=settings.redis_port,
      decode_responses=True
  )

  async def enqueue_job(queue_name: str, job_data: Dict[str, Any]):
      """Add job to queue."""
      await redis_client.rpush(f"queue:{queue_name}", json.dumps(job_data))

  async def dequeue_job(queue_name: str) -> Dict[str, Any]:
      """Pop job from queue (blocking)."""
      _, job_json = await redis_client.blpop(f"queue:{queue_name}")
      return json.loads(job_json)

  async def move_to_dlq(queue_name: str, job_data: Dict[str, Any], error: str):
      """Move failed job to dead-letter queue."""
      dlq_entry = {**job_data, "error": error}
      await redis_client.rpush(f"dlq:{queue_name}", json.dumps(dlq_entry))
  ```

- [ ] **Create worker pool** in `src/shared/workers.py`:
  ```python
  import asyncio
  from typing import Callable
  from src.shared.queue import dequeue_job, move_to_dlq
  from src.shared.observability import logger

  async def worker(queue_name: str, handler: Callable, worker_id: int):
      """Generic worker that processes jobs."""
      logger.info("worker_started", queue=queue_name, worker_id=worker_id)

      while True:
          try:
              job_data = await dequeue_job(queue_name)
              await handler(job_data)
          except Exception as e:
              logger.error("job_failed", queue=queue_name, error=str(e))
              await move_to_dlq(queue_name, job_data, str(e))

  async def start_workers(queue_name: str, handler: Callable, num_workers: int):
      """Start worker pool."""
      tasks = [
          asyncio.create_task(worker(queue_name, handler, i))
          for i in range(num_workers)
      ]
      await asyncio.gather(*tasks)
  ```

#### Deliverables:
- ✅ `src/shared/queue.py` with Redis operations
- ✅ `src/shared/workers.py` with worker pool
- ✅ Dead-letter queue implementation

---

## Phase 3: Transcription & NLP

**Duration**: Week 3-4 (10-14 days)
**Goal**: Convert audio to text and extract structured knowledge

### 3.1 Agent-ASR: Transcription

**Purpose**: Transcribe audio using Whisper

#### Tasks:
- [ ] **Implement Whisper transcription** in `src/agents/asr.py`:
  ```python
  import whisper
  import json
  from pathlib import Path
  from src.shared.storage import MinIOClient
  from src.shared.queue import enqueue_job
  from src.shared.observability import logger

  model = whisper.load_model("base")  # or "medium", "large"

  async def transcribe_audio(job_data: dict):
      """Transcribe audio to JSONL transcript."""
      video_id = job_data['video_id']
      audio_key = job_data['audio_key']

      # Download from MinIO
      storage = MinIOClient()
      local_audio = f"/tmp/{video_id}.m4a"
      storage.download_file(audio_key, local_audio)

      # Transcribe
      result = model.transcribe(local_audio, verbose=True)

      # Convert to JSONL
      transcript_lines = []
      for i, segment in enumerate(result['segments']):
          transcript_lines.append(json.dumps({
              "video_id": video_id,
              "speaker": "Unknown",  # TODO: Add speaker diarization
              "start": segment['start'],
              "end": segment['end'],
              "text": segment['text'].strip(),
              "seq": i
          }))

      # Upload transcript to MinIO
      transcript_path = f"/tmp/{video_id}.jsonl"
      Path(transcript_path).write_text("\n".join(transcript_lines))
      storage.upload_file(transcript_path, f"transcripts/{video_id}.jsonl")

      # Enqueue NLP job
      await enqueue_job('nlp', {
          'video_id': video_id,
          'transcript_key': f"transcripts/{video_id}.jsonl"
      })

      logger.info("transcription_complete", video_id=video_id, segments=len(result['segments']))
  ```

- [ ] **Add speaker diarization** (optional, Phase 7):
  ```python
  # Use pyannote.audio or similar for speaker detection
  from pyannote.audio import Pipeline

  diarization_pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization")
  ```

- [ ] **Optimize with faster-whisper**:
  ```python
  from faster_whisper import WhisperModel

  model = WhisperModel("base", device="cpu", compute_type="int8")
  segments, info = model.transcribe(audio_path, beam_size=5)
  ```

#### Deliverables:
- ✅ `src/agents/asr.py` with Whisper integration
- ✅ JSONL transcript format
- ✅ MinIO upload of transcripts
- ✅ Job enqueuing to NLP agent

---

### 3.2 Agent-NLP: Entity & Fact Extraction

**Purpose**: Extract entities, relationships, and generate embeddings

#### Tasks:
- [ ] **Set up spaCy** in `src/agents/nlp.py`:
  ```python
  import spacy
  import json
  from sentence_transformers import SentenceTransformer
  from presidio_analyzer import AnalyzerEngine
  from src.shared.storage import MinIOClient
  from src.shared.queue import enqueue_job
  from src.shared.models import TranscriptSegment, KGFact

  nlp = spacy.load("en_core_web_sm")
  embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
  pii_analyzer = AnalyzerEngine()

  async def process_transcript(job_data: dict):
      """Extract entities, facts, and embeddings."""
      video_id = job_data['video_id']
      transcript_key = job_data['transcript_key']

      # Download transcript
      storage = MinIOClient()
      local_path = f"/tmp/{video_id}.jsonl"
      storage.download_file(transcript_key, local_path)

      segments = [json.loads(line) for line in Path(local_path).read_text().splitlines()]

      facts = []
      vectors = []

      for segment in segments:
          text = segment['text']

          # Redact PII
          pii_results = pii_analyzer.analyze(text=text, language='en')
          # ... redaction logic

          # Extract entities with spaCy
          doc = nlp(text)
          entities = [(ent.text, ent.label_) for ent in doc.ents]

          # Extract facts using LLM (OpenAI/Claude)
          extracted_facts = await extract_facts_with_llm(text, entities, segment)
          facts.extend(extracted_facts)

          # Generate embedding
          embedding = embedding_model.encode(text)
          vectors.append({
              'id': f"yt:{video_id}#{segment['seq']}",
              'values': embedding.tolist(),
              'metadata': {
                  'videoId': video_id,
                  'speaker': segment['speaker'],
                  'start': segment['start'],
                  'end': segment['end'],
                  'entities': entities
              }
          })

      # Enqueue KG and Vector jobs
      await enqueue_job('kg', {'video_id': video_id, 'facts': facts})
      await enqueue_job('vector', {'video_id': video_id, 'vectors': vectors})
  ```

- [ ] **Implement LLM-based fact extraction**:
  ```python
  from openai import AsyncOpenAI

  openai_client = AsyncOpenAI(api_key=settings.openai_api_key)

  async def extract_facts_with_llm(text: str, entities: list, segment: dict):
      """Use LLM to extract structured facts."""
      prompt = f"""
      Extract structured facts from this transcript segment:
      Text: {text}
      Entities: {entities}

      Return facts in this format:
      - Subject (person/org) - Predicate (PREFERS, KNOWS_SKILL) - Object (topic/product)
      - Include confidence score (0-1)
      """

      response = await openai_client.chat.completions.create(
          model="gpt-4o-mini",
          messages=[{"role": "user", "content": prompt}],
          temperature=0.3
      )

      # Parse response into KGFact objects
      # ... parsing logic
      return facts
  ```

- [ ] **Add PII redaction**:
  ```python
  def redact_pii(text: str, pii_results) -> str:
      """Redact PII before embedding."""
      redacted = text
      for result in sorted(pii_results, key=lambda x: x.start, reverse=True):
          redacted = redacted[:result.start] + "[REDACTED]" + redacted[result.end:]
      return redacted
  ```

#### Deliverables:
- ✅ `src/agents/nlp.py` with spaCy and LLM extraction
- ✅ PII redaction with presidio
- ✅ Embedding generation with SentenceTransformers
- ✅ Job enqueuing to KG and Vector agents

---

## Phase 4: Knowledge Storage

**Duration**: Week 4-5 (10-14 days)
**Goal**: Store facts in Neo4j and embeddings in Qdrant

### 4.1 Agent-KG: Knowledge Graph Writer

**Purpose**: Write facts to Neo4j with confidence and provenance

#### Tasks:
- [ ] **Implement Neo4j client** in `src/agents/kg.py`:
  ```python
  from neo4j import GraphDatabase
  from typing import List
  from src.shared.config import settings
  from src.shared.models import KGFact
  from src.shared.observability import logger

  class KnowledgeGraphClient:
      def __init__(self):
          self.driver = GraphDatabase.driver(
              settings.neo4j_uri,
              auth=(settings.neo4j_user, settings.neo4j_password)
          )

      def upsert_fact(self, fact: KGFact):
          """Insert or update a fact in the KG."""
          with self.driver.session() as session:
              session.execute_write(self._create_fact, fact)

      @staticmethod
      def _create_fact(tx, fact: KGFact):
          """Cypher query to create nodes and relationships."""
          query = """
          MERGE (s:Person {id: $subject})
          ON CREATE SET s.name = $subject

          MERGE (o:Topic {name: $object})

          MERGE (s)-[r:PREFERS]->(o)
          SET r.confidence = $confidence,
              r.timestamp = $ts,
              r.quote = $quote,
              r.source_video = $source_video
          """
          tx.run(query,
              subject=fact.s,
              object=fact.o,
              confidence=fact.confidence,
              ts=fact.ts,
              quote=fact.quote,
              source_video=fact.source_video
          )

  async def write_facts_to_kg(job_data: dict):
      """Process KG job and write facts."""
      video_id = job_data['video_id']
      facts = [KGFact(**f) for f in job_data['facts']]

      kg_client = KnowledgeGraphClient()

      for fact in facts:
          kg_client.upsert_fact(fact)

      logger.info("kg_write_complete", video_id=video_id, fact_count=len(facts))
  ```

- [ ] **Handle different relationship types**:
  ```python
  def upsert_preference(self, subject: str, object: str, confidence: float, metadata: dict):
      """Create PREFERS relationship."""
      # Implementation
      pass

  def upsert_skill(self, subject: str, skill: str, level: str, evidence: str):
      """Create KNOWS_SKILL relationship."""
      # Implementation
      pass

  def upsert_event(self, event_id: str, involves: List[str], source: str):
      """Create Event node with INVOLVES relationships."""
      # Implementation
      pass
  ```

- [ ] **Add batch operations**:
  ```python
  def batch_upsert_facts(self, facts: List[KGFact]):
      """Batch insert for performance."""
      with self.driver.session() as session:
          session.execute_write(self._batch_create_facts, facts)
  ```

#### Deliverables:
- ✅ `src/agents/kg.py` with Neo4j client
- ✅ Fact upsert with confidence and provenance
- ✅ Support for all relationship types
- ✅ Batch operations for performance

---

### 4.2 Agent-Vector: Vector Database Writer

**Purpose**: Store embeddings in Qdrant

#### Tasks:
- [ ] **Implement Qdrant client** in `src/agents/vector.py`:
  ```python
  from qdrant_client import QdrantClient
  from qdrant_client.models import Distance, VectorParams, PointStruct
  from src.shared.config import settings
  from src.shared.observability import logger

  class VectorStoreClient:
      def __init__(self):
          self.client = QdrantClient(
              host=settings.qdrant_host,
              port=settings.qdrant_port
          )
          self._ensure_collection()

      def _ensure_collection(self):
          """Create collection if not exists."""
          collections = self.client.get_collections().collections
          if settings.qdrant_collection not in [c.name for c in collections]:
              self.client.create_collection(
                  collection_name=settings.qdrant_collection,
                  vectors_config=VectorParams(size=384, distance=Distance.COSINE)
              )

      def upsert_vectors(self, vectors: List[dict]):
          """Upsert embeddings with metadata."""
          points = [
              PointStruct(
                  id=v['id'],
                  vector=v['values'],
                  payload=v['metadata']
              )
              for v in vectors
          ]

          self.client.upsert(
              collection_name=settings.qdrant_collection,
              points=points
          )

  async def write_vectors(job_data: dict):
      """Process vector job and write to Qdrant."""
      video_id = job_data['video_id']
      vectors = job_data['vectors']

      vector_client = VectorStoreClient()
      vector_client.upsert_vectors(vectors)

      logger.info("vector_write_complete", video_id=video_id, vector_count=len(vectors))
  ```

- [ ] **Add search functionality**:
  ```python
  def search(self, query_vector: List[float], limit: int = 10, filters: dict = None):
      """Search for similar vectors."""
      results = self.client.search(
          collection_name=settings.qdrant_collection,
          query_vector=query_vector,
          limit=limit,
          query_filter=filters  # e.g., {"videoId": "ABCD1234"}
      )
      return results
  ```

#### Deliverables:
- ✅ `src/agents/vector.py` with Qdrant client
- ✅ Collection creation and vector upsert
- ✅ Semantic search functionality

---

## Phase 5: RAG Service

**Duration**: Week 5-6 (10-14 days)
**Goal**: Build chatbot API with grounded answers

### 5.1 RAG Service Core

**Purpose**: Accept questions and orchestrate KG + Vector search

#### Tasks:
- [ ] **Create FastAPI service** in `src/services/rag_service.py`:
  ```python
  from fastapi import FastAPI, HTTPException
  from src.shared.models import ChatbotRequest, ChatbotResponse
  from src.agents.kg import KnowledgeGraphClient
  from src.agents.vector import VectorStoreClient
  from src.services.scoring import calculate_score
  from src.services.llm import synthesize_answer
  from sentence_transformers import SentenceTransformer

  app = FastAPI(title="Knowledge Graph RAG Service")

  embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
  kg_client = KnowledgeGraphClient()
  vector_client = VectorStoreClient()

  @app.post("/ask", response_model=ChatbotResponse)
  async def ask_question(request: ChatbotRequest):
      """Answer user question using KG + Vector RAG."""

      # 1. Parse query and extract entities
      entities = extract_entities(request.question)

      # 2. Query Knowledge Graph
      kg_facts = kg_client.query_facts(entities)

      # 3. Query Vector DB
      query_embedding = embedding_model.encode(request.question)
      vector_results = vector_client.search(
          query_vector=query_embedding.tolist(),
          limit=request.max_results
      )

      # 4. Calculate confidence score
      score = calculate_score(kg_facts, vector_results)

      # 5. Synthesize answer with LLM
      answer = await synthesize_answer(
          question=request.question,
          kg_facts=kg_facts,
          vector_passages=vector_results
      )

      # 6. Extract sources
      sources = extract_sources(kg_facts, vector_results)

      return ChatbotResponse(
          answer=answer,
          sources=sources,
          score=score,
          kg_facts=kg_facts,
          vector_passages=[v.payload for v in vector_results]
      )
  ```

- [ ] **Implement entity extraction**:
  ```python
  import spacy

  nlp = spacy.load("en_core_web_sm")

  def extract_entities(question: str) -> List[str]:
      """Extract entities from user question."""
      doc = nlp(question)
      return [ent.text for ent in doc.ents]
  ```

- [ ] **Implement KG querying** in `src/agents/kg.py`:
  ```python
  def query_facts(self, entities: List[str]) -> List[dict]:
      """Query facts related to entities."""
      with self.driver.session() as session:
          query = """
          MATCH (s)-[r]->(o)
          WHERE s.name IN $entities OR o.name IN $entities
          RETURN s.name as subject, type(r) as predicate, o.name as object,
                 r.confidence as confidence, r.quote as quote, r.timestamp as ts
          ORDER BY r.confidence DESC
          LIMIT 20
          """
          result = session.run(query, entities=entities)
          return [dict(record) for record in result]
  ```

#### Deliverables:
- ✅ `src/services/rag_service.py` with FastAPI endpoints
- ✅ Entity extraction from questions
- ✅ KG and Vector query orchestration

---

### 5.2 Scoring Engine

**Purpose**: Calculate confidence scores for answers

#### Tasks:
- [ ] **Implement scoring** in `src/services/scoring.py`:
  ```python
  from typing import List

  def calculate_score(kg_facts: List[dict], vector_results: List) -> float:
      """Calculate confidence score for answer.

      Formula: score = 0.6 * KG_support + 0.4 * Vector_support
      """

      # KG support: average confidence weighted by number of facts
      if kg_facts:
          avg_confidence = sum(f['confidence'] for f in kg_facts) / len(kg_facts)
          fact_count_bonus = min(len(kg_facts) / 10, 1.0)  # Max bonus at 10 facts
          kg_support = avg_confidence * (0.7 + 0.3 * fact_count_bonus)
      else:
          kg_support = 0.0

      # Vector support: average similarity score
      if vector_results:
          vector_support = sum(v.score for v in vector_results) / len(vector_results)
      else:
          vector_support = 0.0

      # Weighted combination
      final_score = 0.6 * kg_support + 0.4 * vector_support

      return round(final_score, 2)
  ```

- [ ] **Add detailed scoring breakdown**:
  ```python
  def calculate_detailed_score(kg_facts: List[dict], vector_results: List) -> dict:
      """Return detailed scoring breakdown."""
      return {
          'kg_support': calculate_kg_support(kg_facts),
          'vector_support': calculate_vector_support(vector_results),
          'fact_count': len(kg_facts),
          'passage_count': len(vector_results),
          'final_score': calculate_score(kg_facts, vector_results)
      }
  ```

#### Deliverables:
- ✅ `src/services/scoring.py` with scoring logic
- ✅ Weighted combination of KG and vector scores
- ✅ Detailed score breakdown

---

### 5.3 LLM Synthesis

**Purpose**: Generate final answer using LLM

#### Tasks:
- [ ] **Implement LLM synthesis** in `src/services/llm.py`:
  ```python
  from openai import AsyncOpenAI
  from anthropic import AsyncAnthropic
  from src.shared.config import settings

  openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
  anthropic_client = AsyncAnthropic(api_key=settings.anthropic_api_key)

  async def synthesize_answer(question: str, kg_facts: List[dict], vector_passages: List) -> str:
      """Synthesize answer using LLM."""

      # Build prompt
      system_prompt = """You are a helpful assistant that answers questions using ONLY the provided facts and passages.
      - Cite sources using [source_id] format
      - If information is insufficient, say so
      - Do not hallucinate or add information not in the context"""

      facts_text = "\n".join([
          f"- {f['subject']} {f['predicate']} {f['object']} (confidence: {f['confidence']}, quote: {f['quote']})"
          for f in kg_facts
      ])

      passages_text = "\n".join([
          f"[{p.id}] {p.payload['text']} (similarity: {p.score})"
          for p in vector_passages
      ])

      user_prompt = f"""
      Question: {question}

      Facts from Knowledge Graph:
      {facts_text}

      Relevant Passages:
      {passages_text}

      Provide a concise answer and cite your sources.
      """

      # Call LLM
      if settings.llm_provider == "openai":
          response = await openai_client.chat.completions.create(
              model="gpt-4o",
              messages=[
                  {"role": "system", "content": system_prompt},
                  {"role": "user", "content": user_prompt}
              ],
              temperature=0.3,
              max_tokens=500
          )
          return response.choices[0].message.content

      elif settings.llm_provider == "anthropic":
          response = await anthropic_client.messages.create(
              model="claude-3-5-sonnet-20241022",
              max_tokens=500,
              system=system_prompt,
              messages=[{"role": "user", "content": user_prompt}]
          )
          return response.content[0].text
  ```

- [ ] **Add streaming support**:
  ```python
  @app.post("/ask/stream")
  async def ask_question_stream(request: ChatbotRequest):
      """Stream answer in real-time."""
      # Implementation with SSE (Server-Sent Events)
      pass
  ```

#### Deliverables:
- ✅ `src/services/llm.py` with OpenAI/Claude integration
- ✅ Prompt engineering for grounded answers
- ✅ Source citation in responses

---

### 5.4 FastAPI Endpoints

#### Tasks:
- [ ] **Add additional endpoints** in `src/main.py`:
  ```python
  from fastapi import FastAPI
  from src.services.rag_service import app as rag_app
  from prometheus_client import make_asgi_app

  app = FastAPI(title="Knowledge Graph RAG API", version="1.0.0")

  # Include RAG routes
  app.mount("/api/v1", rag_app)

  # Health check
  @app.get("/health")
  async def health():
      return {"status": "healthy"}

  # Metrics endpoint
  metrics_app = make_asgi_app()
  app.mount("/metrics", metrics_app)
  ```

- [ ] **Add CORS middleware**:
  ```python
  from fastapi.middleware.cors import CORSMiddleware

  app.add_middleware(
      CORSMiddleware,
      allow_origins=["*"],
      allow_methods=["*"],
      allow_headers=["*"]
  )
  ```

#### Deliverables:
- ✅ Complete FastAPI application
- ✅ Health check and metrics endpoints
- ✅ CORS configuration

---

## Phase 6: Orchestration & Reliability

**Duration**: Week 6-7 (10-14 days)
**Goal**: Production-ready system with observability

### 6.1 Worker Orchestration

#### Tasks:
- [ ] **Create worker launcher** in `scripts/start_workers.py`:
  ```python
  import asyncio
  from src.shared.workers import start_workers
  from src.agents.ingest import ingest_video_with_retry
  from src.agents.asr import transcribe_audio
  from src.agents.nlp import process_transcript
  from src.agents.kg import write_facts_to_kg
  from src.agents.vector import write_vectors

  async def main():
      """Launch all agent workers."""
      await asyncio.gather(
          start_workers('ingest', ingest_video_with_retry, num_workers=4),
          start_workers('asr', transcribe_audio, num_workers=2),
          start_workers('nlp', process_transcript, num_workers=4),
          start_workers('kg', write_facts_to_kg, num_workers=2),
          start_workers('vector', write_vectors, num_workers=2),
      )

  if __name__ == "__main__":
      asyncio.run(main())
  ```

- [ ] **Add graceful shutdown**:
  ```python
  import signal

  shutdown_event = asyncio.Event()

  def signal_handler(signum, frame):
      shutdown_event.set()

  signal.signal(signal.SIGINT, signal_handler)
  signal.signal(signal.SIGTERM, signal_handler)
  ```

#### Deliverables:
- ✅ Worker launcher script
- ✅ Graceful shutdown handling

---

### 6.2 Observability Stack

#### Tasks:
- [ ] **Create Prometheus config** in `config/prometheus.yml`:
  ```yaml
  global:
    scrape_interval: 15s

  scrape_configs:
    - job_name: 'rag-service'
      static_configs:
        - targets: ['host.docker.internal:8000']
  ```

- [ ] **Add Grafana dashboards** in `config/grafana/dashboards/`:
  - Pipeline overview (job throughput, latency)
  - Agent health (success/failure rates)
  - Queue metrics (depth, processing time)
  - LLM metrics (tokens used, response time)

- [ ] **Enhance metrics** in `src/shared/observability.py`:
  ```python
  from prometheus_client import Counter, Histogram, Gauge, Summary

  # Job metrics
  job_duration = Histogram(
      'job_duration_seconds',
      'Job duration in seconds',
      ['agent', 'status'],
      buckets=[1, 5, 10, 30, 60, 120, 300]
  )

  job_count = Counter(
      'job_total',
      'Total number of jobs',
      ['agent', 'status']
  )

  # Queue metrics
  queue_size = Gauge(
      'queue_size',
      'Number of jobs in queue',
      ['queue_name']
  )

  # LLM metrics
  llm_tokens = Counter(
      'llm_tokens_total',
      'Total tokens used',
      ['provider', 'model']
  )

  llm_latency = Summary(
      'llm_latency_seconds',
      'LLM response latency',
      ['provider', 'model']
  )
  ```

#### Deliverables:
- ✅ Prometheus configuration
- ✅ Grafana dashboards
- ✅ Comprehensive metrics instrumentation

---

### 6.3 Testing

#### Tasks:
- [ ] **Unit tests** in `tests/unit/`:
  ```python
  # tests/unit/test_scoring.py
  from src.services.scoring import calculate_score

  def test_scoring_with_kg_and_vector():
      kg_facts = [{'confidence': 0.8}, {'confidence': 0.9}]
      vector_results = [MockResult(score=0.85), MockResult(score=0.90)]

      score = calculate_score(kg_facts, vector_results)
      assert 0.8 <= score <= 1.0
  ```

- [ ] **Integration tests** in `tests/integration/`:
  ```python
  # tests/integration/test_pipeline.py
  import pytest

  @pytest.mark.asyncio
  async def test_full_pipeline():
      """Test end-to-end ingestion pipeline."""
      # Enqueue test video
      # Wait for processing
      # Verify KG and Vector storage
      pass
  ```

- [ ] **Set up pytest**:
  ```bash
  pytest tests/ --cov=src --cov-report=html
  ```

#### Deliverables:
- ✅ Unit tests for all modules
- ✅ Integration tests for pipelines
- ✅ Test coverage report

---

## Phase 7: Documentation & Polish

**Duration**: Week 7-8 (10-14 days)
**Goal**: Comprehensive documentation and deployment guides

### 7.1 Documentation

#### Tasks:
- [ ] **Create README.md**:
  ```markdown
  # Knowledge Graph RAG Chatbot

  ## Quick Start

  ### 1. Start Services
  docker-compose up -d

  ### 2. Initialize Schema
  python scripts/init_neo4j_schema.py

  ### 3. Start Workers
  python scripts/start_workers.py

  ### 4. Start RAG Service
  uvicorn src.main:app --host 0.0.0.0 --port 8000

  ### 5. Ingest Content
  python -m src.agents.search --query "startup interviews" --max 50

  ### 6. Ask Questions
  curl -X POST http://localhost:8000/api/v1/ask \
    -H "Content-Type: application/json" \
    -d '{"question": "What does Alice prefer for backend development?"}'
  ```

- [ ] **Create API documentation**:
  - OpenAPI/Swagger UI at `/docs`
  - Example requests and responses
  - Authentication guide (if added)

- [ ] **Create architecture diagram**:
  ```mermaid
  graph TB
      YT[YouTube] -->|yt-dlp| AgentSearch[Agent-Search]
      AgentSearch -->|enqueue| Redis[Redis Queue]
      Redis --> AgentIngest[Agent-Ingest]
      AgentIngest -->|upload| MinIO[MinIO]
      Redis --> AgentASR[Agent-ASR]
      AgentASR -->|transcribe| Whisper[Whisper]
      Redis --> AgentNLP[Agent-NLP]
      AgentNLP -->|extract| spaCy[spaCy + LLM]
      Redis --> AgentKG[Agent-KG]
      AgentKG -->|write| Neo4j[Neo4j]
      Redis --> AgentVector[Agent-Vector]
      AgentVector -->|embed| Qdrant[Qdrant]

      User[User] -->|question| RAG[RAG Service]
      RAG -->|query| Neo4j
      RAG -->|search| Qdrant
      RAG -->|synthesize| LLM[OpenAI/Claude]
      RAG -->|answer| User
  ```

- [ ] **Create troubleshooting guide**:
  - Common errors and solutions
  - Debugging tips
  - Performance tuning

#### Deliverables:
- ✅ Comprehensive README.md
- ✅ API documentation
- ✅ Architecture diagrams
- ✅ Troubleshooting guide

---

### 7.2 Production Readiness

#### Tasks:
- [ ] **Add configuration for production**:
  - Environment-specific configs
  - Secrets management
  - Database migration scripts

- [ ] **Add Docker build** in `Dockerfile`:
  ```dockerfile
  FROM python:3.11-slim

  WORKDIR /app

  COPY requirements.txt .
  RUN pip install --no-cache-dir -r requirements.txt

  COPY src/ ./src/

  CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
  ```

- [ ] **Add deployment guides**:
  - AWS ECS deployment
  - Kubernetes manifests
  - Scaling recommendations

#### Deliverables:
- ✅ Production Dockerfile
- ✅ Deployment guides
- ✅ Scaling documentation

---

## Implementation Timeline

| Phase | Duration | Start | End | Key Deliverables |
|-------|----------|-------|-----|------------------|
| **Phase 1**: Infrastructure | 5-7 days | Week 1 | Week 1 | Docker setup, project structure, data models |
| **Phase 2**: Ingestion | 10-14 days | Week 2 | Week 3 | Search, ingest, MinIO storage, job queue |
| **Phase 3**: Transcription & NLP | 10-14 days | Week 3 | Week 4 | Whisper, spaCy, LLM extraction, embeddings |
| **Phase 4**: Knowledge Storage | 10-14 days | Week 4 | Week 5 | Neo4j client, Qdrant client, batch ops |
| **Phase 5**: RAG Service | 10-14 days | Week 5 | Week 6 | FastAPI, scoring, LLM synthesis |
| **Phase 6**: Orchestration | 10-14 days | Week 6 | Week 7 | Workers, observability, testing |
| **Phase 7**: Documentation | 10-14 days | Week 7 | Week 8 | README, API docs, deployment guides |

**Total Duration**: ~8 weeks (56 days) for full implementation

---

## Success Metrics

### Functional Metrics
- ✅ Successfully ingest 100+ YouTube videos
- ✅ Generate transcripts with <5% word error rate
- ✅ Extract 1000+ facts with >80% accuracy
- ✅ Store 10,000+ vector embeddings
- ✅ Answer questions with >0.75 average confidence score

### Performance Metrics
- ✅ Ingestion: <5 minutes per 30-minute video
- ✅ Transcription: <1x realtime (30min audio → <30min processing)
- ✅ RAG response: <3 seconds end-to-end
- ✅ Worker throughput: >100 jobs/hour per agent type

### Reliability Metrics
- ✅ Job success rate: >95%
- ✅ System uptime: >99%
- ✅ Retry success rate: >80% on first retry

### Quality Metrics
- ✅ Answer accuracy: >85% (human evaluation)
- ✅ Source citation rate: 100% (all answers cite sources)
- ✅ Hallucination rate: <5%

---

## Risk Mitigation

### Technical Risks
| Risk | Mitigation |
|------|-----------|
| LLM hallucinations | Strict grounding in KG facts + vector passages, confidence scores |
| Poor transcription quality | Use Whisper Large model, add manual correction pipeline |
| Slow vector search | Optimize Qdrant indexing, add caching layer |
| Memory issues with Whisper | Use faster-whisper with quantization, process in batches |

### Operational Risks
| Risk | Mitigation |
|------|-----------|
| Job queue overflow | Add queue monitoring, backpressure handling |
| Neo4j performance | Index optimization, query profiling, sharding |
| Cost overruns (API calls) | Rate limiting, caching, use local models where possible |

---

## Next Steps

### Immediate (Week 1)
1. ✅ Update docker-compose.yml
2. ✅ Create project structure
3. ✅ Set up virtual environment
4. ✅ Install dependencies
5. ✅ Initialize Neo4j schema

### Short-term (Week 2-3)
1. Implement Agent-Search and Agent-Ingest
2. Set up MinIO storage
3. Create Redis job queue
4. Build worker pool

### Medium-term (Week 4-6)
1. Implement transcription and NLP pipelines
2. Build Knowledge Graph writer
3. Implement Vector storage
4. Create RAG service

### Long-term (Week 7-8)
1. Add observability
2. Write comprehensive tests
3. Create documentation
4. Prepare for production deployment

---

## Appendix

### A. Technology Stack Summary

| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| API Framework | FastAPI | 0.109.0 | REST API |
| Job Queue | Redis | 7.2 | Async job processing |
| Knowledge Graph | Neo4j | 5.25 | Structured facts |
| Vector DB | Qdrant | 1.8.4 | Semantic search |
| Object Storage | MinIO | latest | Audio/transcripts |
| Transcription | Whisper | latest | Speech-to-text |
| NLP | spaCy | 3.7.2 | Entity extraction |
| Embeddings | SentenceTransformers | 2.2.2 | Text embeddings |
| LLM | OpenAI/Claude | latest | Answer synthesis |
| Observability | Prometheus/Grafana | latest | Metrics & dashboards |

### B. Resource Requirements

#### Development Environment
- **CPU**: 8 cores (4 for Whisper, 4 for workers)
- **RAM**: 16GB (8GB for services, 8GB for Whisper)
- **Disk**: 100GB (transcripts, models, logs)
- **GPU**: Optional (speeds up Whisper 3-5x)

#### Production Environment (per instance)
- **API Service**: 2 CPU, 4GB RAM
- **Workers**: 4 CPU, 8GB RAM (per worker type)
- **Neo4j**: 4 CPU, 8GB RAM
- **Qdrant**: 2 CPU, 4GB RAM
- **Redis**: 1 CPU, 2GB RAM
- **MinIO**: 2 CPU, 4GB RAM

### C. Estimated Costs (Monthly, Production)

| Service | Provider | Cost |
|---------|----------|------|
| Compute (ECS/K8s) | AWS | $200-400 |
| Neo4j (Managed) | Neo4j Aura | $100-200 |
| Qdrant (Managed) | Qdrant Cloud | $50-100 |
| Object Storage (S3) | AWS | $20-50 |
| LLM API Calls | OpenAI | $100-500 |
| **Total** | | **$470-1,250** |

*Costs assume ~1000 videos, ~100K queries/month*

---

**Document End**
