"""Main FastAPI application."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app
from datetime import datetime
from src.shared.models import ChatbotRequest, ChatbotResponse, HealthCheckResponse
from src.services.rag_service import ask_question
from src.shared.observability import logger, http_requests, http_request_duration
from src.shared.config import settings
import time


# Create FastAPI app
app = FastAPI(
    title="Knowledge Graph RAG Chatbot API",
    description="Answer questions using Knowledge Graph + Vector RAG",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def metrics_middleware(request, call_next):
    """Track request metrics."""
    start_time = time.time()

    response = await call_next(request)

    duration = time.time() - start_time
    http_request_duration.labels(
        method=request.method,
        endpoint=request.url.path
    ).observe(duration)

    http_requests.labels(
        method=request.method,
        endpoint=request.url.path,
        status=response.status_code
    ).inc()

    return response


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Knowledge Graph RAG Chatbot",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health", response_model=HealthCheckResponse)
async def health():
    """Health check endpoint."""
    # Check service dependencies
    services = {
        "api": "healthy",
        "redis": "unknown",
        "neo4j": "unknown",
        "qdrant": "unknown",
        "minio": "unknown"
    }

    # In production, add actual health checks for each service

    return HealthCheckResponse(
        status="healthy",
        timestamp=datetime.utcnow(),
        services=services
    )


@app.post("/api/v1/ask", response_model=ChatbotResponse)
async def ask(request: ChatbotRequest):
    """
    Ask a question to the RAG chatbot.

    The system will:
    1. Extract entities from the question
    2. Query Knowledge Graph for relevant facts
    3. Search vector database for similar passages
    4. Calculate confidence score
    5. Synthesize answer using LLM

    Returns answer with sources and confidence score.
    """
    try:
        logger.info("api_request_received", question=request.question)
        response = await ask_question(request)
        return response
    except Exception as e:
        logger.error("api_request_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# Mount Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    logger.info("api_starting", host=settings.api_host, port=settings.api_port)


# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("api_shutting_down")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )
