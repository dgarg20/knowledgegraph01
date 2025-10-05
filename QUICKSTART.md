# Quick Start Guide - 5 Minutes to Running System

## Step 1: Start Services (1 minute)

```bash
docker-compose up -d
```

Wait for all services to be healthy:
```bash
docker-compose ps
```

## Step 2: Install Dependencies (2 minutes)

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install packages
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm
```

## Step 3: Configure API Keys (30 seconds)

```bash
cp .env.example .env
```

Edit `.env` and add your OpenAI API key:
```
OPENAI_API_KEY=sk-your-key-here
```

## Step 4: Initialize Neo4j (30 seconds)

```bash
python scripts/init_neo4j_schema.py
```

## Step 5: Start Workers & API (1 minute)

Terminal 1 - Start workers:
```bash
python scripts/start_workers.py
```

Terminal 2 - Start API:
```bash
python src/main.py
```

## Step 6: Ingest Content (Async)

Terminal 3:
```bash
# Ingest a few videos
python -m src.agents.search search --query "python programming" --max-results 3
```

Workers will automatically process the videos through the pipeline.

## Step 7: Test the System

Wait 5-10 minutes for processing, then ask a question:

```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is Python used for?"}'
```

## Monitoring

- **API**: http://localhost:8000/docs
- **Neo4j**: http://localhost:7474 (neo4j/test12345)
- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090

## Troubleshooting

**Workers not starting?**
```bash
# Check Redis
docker-compose logs redis

# Restart workers
python scripts/start_workers.py
```

**API errors?**
```bash
# Check .env file has API key
cat .env | grep OPENAI_API_KEY

# Check logs
docker-compose logs
```

**No results?**
```bash
# Check if videos are being processed
redis-cli -h localhost -p 6379 LLEN queue:ingest

# Check Neo4j
# Visit http://localhost:7474 and run: MATCH (n) RETURN count(n)
```

## Next Steps

1. Read full documentation in `README.md`
2. Review implementation details in `implementation.md`
3. Check architecture in `TDD-KnowledgeGraph-RAG.md`

---

**That's it! You now have a running Knowledge Graph RAG system.**
