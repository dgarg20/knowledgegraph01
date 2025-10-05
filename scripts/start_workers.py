"""Start all agent workers."""

import asyncio
import sys
sys.path.append('.')

from src.shared.workers import run_multiple_pools
from src.agents.ingest import ingest_video
from src.agents.asr import transcribe_audio
from src.agents.nlp import process_transcript
from src.agents.kg import write_facts_to_kg
from src.agents.vector import write_vectors
from src.shared.config import settings
from src.shared.observability import logger


async def main():
    """Launch all agent worker pools."""
    logger.info("starting_all_workers", max_workers=settings.max_workers)

    pool_configs = [
        {
            "queue_name": "ingest",
            "handler": ingest_video,
            "num_workers": settings.max_workers,
            "max_retries": 3
        },
        {
            "queue_name": "asr",
            "handler": transcribe_audio,
            "num_workers": 2,  # Transcription is CPU-intensive
            "max_retries": 2
        },
        {
            "queue_name": "nlp",
            "handler": process_transcript,
            "num_workers": settings.max_workers,
            "max_retries": 3
        },
        {
            "queue_name": "kg",
            "handler": write_facts_to_kg,
            "num_workers": 2,
            "max_retries": 3
        },
        {
            "queue_name": "vector",
            "handler": write_vectors,
            "num_workers": 2,
            "max_retries": 3
        },
    ]

    try:
        await run_multiple_pools(pool_configs)
    except KeyboardInterrupt:
        logger.info("workers_interrupted_by_user")
    except Exception as e:
        logger.error("workers_failed", error=str(e))
        raise


if __name__ == "__main__":
    asyncio.run(main())
