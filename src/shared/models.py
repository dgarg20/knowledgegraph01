"""Pydantic models for data contracts."""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class TranscriptSegment(BaseModel):
    """A segment of transcribed audio."""
    video_id: str
    speaker: str = "Unknown"
    start: float  # Timestamp in seconds
    end: float
    text: str
    seq: int  # Sequence number


class KGFact(BaseModel):
    """A fact to be stored in the Knowledge Graph."""
    s: str  # Subject (entity)
    p: str  # Predicate (relationship type)
    o: str  # Object (entity)
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score")
    ts: float = Field(description="Timestamp in video")
    quote: str = Field(description="Supporting quote from transcript")
    source_video: str = Field(description="Video ID")


class VectorPayload(BaseModel):
    """Vector embedding with metadata."""
    id: str  # Format: "yt:{video_id}#{seq}"
    values: List[float]
    metadata: Dict[str, Any]


class ChatbotRequest(BaseModel):
    """Request to the RAG chatbot."""
    question: str = Field(min_length=1, description="User's question")
    max_results: int = Field(default=10, ge=1, le=50, description="Max results to return")


class ChatbotResponse(BaseModel):
    """Response from the RAG chatbot."""
    answer: str
    sources: List[str]
    score: float = Field(ge=0.0, le=1.0, description="Confidence score")
    kg_facts: Optional[List[Dict[str, Any]]] = None
    vector_passages: Optional[List[Dict[str, Any]]] = None


class JobData(BaseModel):
    """Generic job data for queue."""
    job_id: str
    job_type: str
    payload: Dict[str, Any]
    created_at: datetime = Field(default_factory=datetime.utcnow)
    retry_count: int = 0


class IngestJobPayload(BaseModel):
    """Payload for ingest job."""
    video_id: str
    url: str
    title: str


class ASRJobPayload(BaseModel):
    """Payload for ASR (transcription) job."""
    video_id: str
    audio_key: str


class NLPJobPayload(BaseModel):
    """Payload for NLP extraction job."""
    video_id: str
    transcript_key: str


class KGJobPayload(BaseModel):
    """Payload for Knowledge Graph write job."""
    video_id: str
    facts: List[Dict[str, Any]]


class VectorJobPayload(BaseModel):
    """Payload for Vector DB write job."""
    video_id: str
    vectors: List[Dict[str, Any]]


class HealthCheckResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: datetime
    services: Dict[str, str]
