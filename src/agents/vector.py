"""Agent-Vector: Vector database writer for Qdrant."""

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from typing import List, Dict, Any
from src.shared.config import settings
from src.shared.observability import logger, vectors_upserted, db_query_duration


class VectorStoreClient:
    """Qdrant vector database client."""

    def __init__(self):
        self.client = QdrantClient(
            host=settings.qdrant_host,
            port=settings.qdrant_port
        )
        self._ensure_collection()
        logger.info("qdrant_connected", host=settings.qdrant_host, port=settings.qdrant_port)

    def _ensure_collection(self):
        """Create collection if not exists."""
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]

        if settings.qdrant_collection not in collection_names:
            self.client.create_collection(
                collection_name=settings.qdrant_collection,
                vectors_config=VectorParams(
                    size=settings.embedding_dimension,
                    distance=Distance.COSINE
                )
            )
            logger.info("qdrant_collection_created", collection=settings.qdrant_collection)
        else:
            logger.info("qdrant_collection_exists", collection=settings.qdrant_collection)

    def upsert_vectors(self, vectors: List[Dict[str, Any]]):
        """
        Upsert embeddings with metadata.

        Args:
            vectors: List of vector dicts with id, values, metadata
        """
        with db_query_duration.labels(database='qdrant', operation='upsert').time():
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

            vectors_upserted.inc(len(vectors))

    def search(self, query_vector: List[float], limit: int = 10, filters: dict = None):
        """
        Search for similar vectors.

        Args:
            query_vector: Query embedding
            limit: Max results
            filters: Optional filters

        Returns:
            Search results
        """
        with db_query_duration.labels(database='qdrant', operation='search').time():
            results = self.client.search(
                collection_name=settings.qdrant_collection,
                query_vector=query_vector,
                limit=limit,
                query_filter=filters
            )
            return results


# Global vector client instance
vector_client = None


def get_vector_client() -> VectorStoreClient:
    """Get or create vector client."""
    global vector_client
    if vector_client is None:
        vector_client = VectorStoreClient()
    return vector_client


async def write_vectors(payload: Dict[str, Any]):
    """
    Write vectors to Qdrant.

    Args:
        payload: Job payload with video_id, vectors
    """
    video_id = payload['video_id']
    vectors = payload['vectors']

    logger.info("vector_write_started", video_id=video_id, vector_count=len(vectors))

    try:
        client = get_vector_client()
        client.upsert_vectors(vectors)

        logger.info("vector_write_completed", video_id=video_id, vector_count=len(vectors))

    except Exception as e:
        logger.error("vector_write_failed", video_id=video_id, error=str(e))
        raise
