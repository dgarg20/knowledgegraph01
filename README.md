# Knowledge Graph RAG Chatbot

A production-ready chatbot system that answers questions by combining:
- **Knowledge Graph (Neo4j)** for structured facts and relationships
- **Vector Database (Qdrant)** for semantic search over transcripts
- **Multi-agent pipeline** for ingesting YouTube content
- **RAG (Retrieval Augmented Generation)** with confidence scoring

## Features

- 🎯 Grounded answers from Knowledge Graph + Vector search
- 📊 Confidence scores for every answer
- 🎬 Automatic YouTube video ingestion and transcription
- 🔍 Entity extraction and relationship mapping
- 📈 Full observability with Prometheus & Grafana
- 🐳 Docker Compose for local development

---

## Quick Start

### 1. Prerequisites

- Docker & Docker Compose
- Python 3.9+
- 8GB+ RAM (16GB recommended)
- FFmpeg (for audio processing)

### 2. Start Infrastructure

```bash
# Start all services (Redis, Neo4j, MinIO, Qdrant, Prometheus, Grafana)
docker-compose up -d

# Check services are healthy
docker-compose ps
```

Access services:
- **Neo4j Browser**: http://localhost:7474 (neo4j/test12345)
- **MinIO Console**: http://localhost:9001 (minio/minio123)
- **Qdrant Dashboard**: http://localhost:6333/dashboard
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000 (admin/admin)

### 3. Install Python Dependencies

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm
```

### 4. Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit .env and add your API keys
# Required: OPENAI_API_KEY or ANTHROPIC_API_KEY
nano .env
```

### 5. Initialize Neo4j Schema

```bash
python scripts/init_neo4j_schema.py
```

### 6. Start Workers

```bash
# Start all agent workers
python scripts/start_workers.py
```

This starts 5 agent types:
- **agent-ingest**: Download audio from YouTube
- **agent-asr**: Transcribe audio with Whisper
- **agent-nlp**: Extract entities and embeddings
- **agent-kg**: Write facts to Neo4j
- **agent-vector**: Write embeddings to Qdrant

### 7. Start RAG API

```bash
# In a new terminal
python src/main.py

# Or with uvicorn directly
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

API will be available at: http://localhost:8000

---

## Usage

### Ingest YouTube Content

```bash
# Search YouTube and ingest videos
python -m src.agents.search search --query "startup founder interviews" --max-results 10

# Ingest from a channel
python -m src.agents.search channel --url "https://youtube.com/@lexfridman"

# Ingest from a playlist
python -m src.agents.search playlist --url "https://youtube.com/playlist?list=..."
```

Workers will automatically process the enqueued videos through the pipeline.

### Ask Questions

#### Using cURL

```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What programming languages are mentioned?",
    "max_results": 10
  }'
```

#### Using Python

```python
import requests

response = requests.post('http://localhost:8000/api/v1/ask', json={
    'question': 'What does Alice prefer for backend development?',
    'max_results': 10
})

data = response.json()
print(f"Answer: {data['answer']}")
print(f"Confidence: {data['score']}")
print(f"Sources: {data['sources']}")
```

#### Response Format

```json
{
  "answer": "Alice prefers Kotlin for modern backend development...",
  "sources": ["yt:ABCD1234#42", "yt:EFGH5678#89"],
  "score": 0.82,
  "kg_facts": [
    {
      "subject": "Alice",
      "predicate": "PREFERS",
      "object": "Kotlin",
      "confidence": 0.86,
      "quote": "I prefer Kotlin because..."
    }
  ],
  "vector_passages": [
    {
      "id": "yt:ABCD1234#42",
      "score": 0.89,
      "text": "Transcript excerpt..."
    }
  ]
}
```

### API Documentation

Visit http://localhost:8000/docs for interactive Swagger UI.

---

## Architecture

```
User Question
     ↓
RAG Service
     ├──→ Extract Entities (spaCy)
     ├──→ Query Knowledge Graph (Neo4j)
     ├──→ Vector Search (Qdrant)
     ├──→ Calculate Confidence Score
     └──→ LLM Synthesis (OpenAI/Claude)
          ↓
     Answer + Sources + Score
```

### Ingestion Pipeline

```
YouTube URL
     ↓
Agent-Search → Redis Queue
     ↓
Agent-Ingest → MinIO (audio)
     ↓
Agent-ASR → MinIO (transcript)
     ↓
Agent-NLP → Extract entities & embeddings
     ├──→ Agent-KG → Neo4j
     └──→ Agent-Vector → Qdrant
```

---

## Project Structure

```
knowledgegraph01/
├── src/
│   ├── agents/           # Processing agents
│   │   ├── search.py     # YouTube discovery
│   │   ├── ingest.py     # Audio download
│   │   ├── asr.py        # Transcription
│   │   ├── nlp.py        # Entity extraction
│   │   ├── kg.py         # Knowledge Graph writer
│   │   └── vector.py     # Vector DB writer
│   ├── services/         # RAG services
│   │   ├── rag_service.py # Main RAG orchestration
│   │   ├── scoring.py    # Confidence scoring
│   │   └── llm.py        # LLM synthesis
│   ├── shared/           # Shared utilities
│   │   ├── config.py     # Configuration
│   │   ├── models.py     # Data models
│   │   ├── queue.py      # Redis queue
│   │   ├── storage.py    # MinIO client
│   │   ├── workers.py    # Worker pool
│   │   └── observability.py # Logging & metrics
│   └── main.py           # FastAPI app
├── scripts/
│   ├── init_neo4j_schema.py
│   └── start_workers.py
├── config/
│   ├── prometheus.yml
│   └── grafana/
├── tests/
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

---

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_HOST` | localhost | Redis host |
| `REDIS_PORT` | 6379 | Redis port |
| `NEO4J_URI` | bolt://localhost:7687 | Neo4j connection URI |
| `NEO4J_USER` | neo4j | Neo4j username |
| `NEO4J_PASSWORD` | test12345 | Neo4j password |
| `MINIO_ENDPOINT` | localhost:9000 | MinIO endpoint |
| `QDRANT_HOST` | localhost | Qdrant host |
| `QDRANT_PORT` | 6333 | Qdrant port |
| `OPENAI_API_KEY` | - | OpenAI API key (required) |
| `ANTHROPIC_API_KEY` | - | Anthropic API key (optional) |
| `LLM_PROVIDER` | openai | LLM provider (openai/anthropic) |
| `WHISPER_MODEL` | base | Whisper model size |
| `MAX_WORKERS` | 4 | Worker pool size |

---

## Monitoring

### Prometheus Metrics

Available at: http://localhost:9090

Key metrics:
- `job_duration_seconds` - Job processing time
- `job_total` - Total jobs processed
- `queue_size` - Queue depth
- `llm_tokens_total` - LLM token usage
- `rag_confidence_score` - Answer confidence distribution

### Grafana Dashboards

Available at: http://localhost:3000

Default credentials: admin/admin

Dashboards include:
- Pipeline overview
- Agent health
- LLM usage
- RAG performance

---

## Troubleshooting

### Workers not processing jobs

```bash
# Check Redis connection
docker-compose logs redis

# Check queue size
redis-cli -h localhost -p 6379 LLEN queue:ingest

# Restart workers
pkill -f start_workers.py
python scripts/start_workers.py
```

### Transcription fails

```bash
# Check FFmpeg is installed
ffmpeg -version

# Check Whisper model is loaded
python -c "import whisper; whisper.load_model('base')"

# Use smaller model
# Edit .env: WHISPER_MODEL=tiny
```

### Neo4j connection issues

```bash
# Check Neo4j is running
docker-compose ps neo4j

# Check credentials
docker-compose logs neo4j

# Reset password
docker-compose down -v
docker-compose up -d neo4j
```

### Out of memory

```bash
# Reduce worker pool size
# Edit .env: MAX_WORKERS=2

# Use smaller Whisper model
# Edit .env: WHISPER_MODEL=tiny

# Increase Docker memory limit
# Docker Desktop → Settings → Resources → Memory
```

---

## Development

### Run Tests

```bash
pytest tests/ --cov=src --cov-report=html
```

### Format Code

```bash
black src/
isort src/
```

### Type Checking

```bash
mypy src/
```

---

## Production Deployment

### Environment-Specific Configs

For production, replace local services with managed alternatives:

- **Redis**: AWS ElastiCache, Redis Cloud
- **Neo4j**: Neo4j Aura
- **Qdrant**: Qdrant Cloud
- **MinIO**: AWS S3
- **Monitoring**: AWS CloudWatch, Datadog

### Docker Build

```bash
docker build -t kg-rag-api:latest .
docker run -p 8000:8000 --env-file .env kg-rag-api:latest
```

### Kubernetes Deployment

```bash
kubectl apply -f k8s/
```

---

## Performance Tips

1. **Use GPU for Whisper**: 3-5x faster transcription
   ```python
   # Edit src/agents/asr.py
   model = whisper.load_model("base", device="cuda")
   ```

2. **Batch processing**: Process multiple videos in parallel
   ```bash
   # Increase workers
   MAX_WORKERS=8 python scripts/start_workers.py
   ```

3. **Cache embeddings**: Reuse for similar queries

4. **Index Neo4j**: Add indexes for common queries

5. **Use faster-whisper**: Replace openai-whisper with faster-whisper
   ```bash
   pip install faster-whisper
   ```

---

## Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

---

## License

MIT License - see LICENSE file

---

## Acknowledgments

- OpenAI Whisper for transcription
- spaCy for NLP
- Neo4j for Knowledge Graph
- Qdrant for vector search
- FastAPI for API framework

---

## Support

For issues and questions:
- Open an issue on GitHub
- Check implementation.md for detailed design docs
- Review TDD-KnowledgeGraph-RAG.md for architecture

---

**Built with ❤️ using Python, Neo4j, and Qdrant**
