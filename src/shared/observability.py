"""Observability: structured logging and Prometheus metrics."""

import structlog
from prometheus_client import Counter, Histogram, Gauge, Summary
from src.shared.config import settings


# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer() if settings.log_level == "DEBUG" else structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        getattr(structlog.stdlib, settings.log_level.upper(), structlog.stdlib.INFO)
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


# Prometheus Metrics

# Job metrics
job_duration = Histogram(
    'job_duration_seconds',
    'Job duration in seconds',
    ['agent', 'status'],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600, 1800, 3600]
)

job_count = Counter(
    'job_total',
    'Total number of jobs processed',
    ['agent', 'status']
)

# Queue metrics
queue_size = Gauge(
    'queue_size',
    'Number of jobs in queue',
    ['queue_name']
)

queue_processing_time = Summary(
    'queue_processing_seconds',
    'Time spent processing queue jobs',
    ['queue_name']
)

# LLM metrics
llm_tokens = Counter(
    'llm_tokens_total',
    'Total tokens used by LLM',
    ['provider', 'model', 'type']  # type: prompt or completion
)

llm_latency = Summary(
    'llm_latency_seconds',
    'LLM API call latency',
    ['provider', 'model']
)

llm_errors = Counter(
    'llm_errors_total',
    'Total LLM API errors',
    ['provider', 'error_type']
)

# Database metrics
db_query_duration = Histogram(
    'db_query_duration_seconds',
    'Database query duration',
    ['database', 'operation'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1, 2, 5, 10]
)

db_connection_errors = Counter(
    'db_connection_errors_total',
    'Database connection errors',
    ['database']
)

# API metrics
http_requests = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

http_request_duration = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1, 2, 5]
)

# Agent-specific metrics
videos_ingested = Counter(
    'videos_ingested_total',
    'Total videos ingested'
)

transcripts_created = Counter(
    'transcripts_created_total',
    'Total transcripts created'
)

facts_extracted = Counter(
    'facts_extracted_total',
    'Total facts extracted'
)

vectors_upserted = Counter(
    'vectors_upserted_total',
    'Total vectors upserted'
)

# RAG metrics
rag_queries = Counter(
    'rag_queries_total',
    'Total RAG queries',
    ['status']
)

rag_confidence_score = Histogram(
    'rag_confidence_score',
    'RAG answer confidence scores',
    buckets=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
)
