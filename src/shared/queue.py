"""Redis queue utilities for job management."""

import json
import uuid
from typing import Dict, Any, Optional
from datetime import datetime
import redis.asyncio as redis
from src.shared.config import settings
from src.shared.observability import logger, queue_size


class RedisQueue:
    """Redis-based job queue with DLQ support."""

    def __init__(self):
        self.client: Optional[redis.Redis] = None

    async def connect(self):
        """Connect to Redis."""
        if self.client is None:
            self.client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                decode_responses=True
            )
            await self.client.ping()
            logger.info("redis_connected", host=settings.redis_host, port=settings.redis_port)

    async def disconnect(self):
        """Disconnect from Redis."""
        if self.client:
            await self.client.close()
            logger.info("redis_disconnected")

    async def enqueue(self, queue_name: str, payload: Dict[str, Any]) -> str:
        """
        Add job to queue.

        Args:
            queue_name: Name of the queue
            payload: Job payload data

        Returns:
            job_id: Unique job identifier
        """
        await self.connect()

        job_id = str(uuid.uuid4())
        job_data = {
            "job_id": job_id,
            "queue_name": queue_name,
            "payload": payload,
            "created_at": datetime.utcnow().isoformat(),
            "retry_count": 0
        }

        await self.client.rpush(f"queue:{queue_name}", json.dumps(job_data))

        # Update queue size metric
        size = await self.client.llen(f"queue:{queue_name}")
        queue_size.labels(queue_name=queue_name).set(size)

        logger.info(
            "job_enqueued",
            job_id=job_id,
            queue=queue_name,
            queue_size=size
        )

        return job_id

    async def dequeue(self, queue_name: str, timeout: int = 5) -> Optional[Dict[str, Any]]:
        """
        Pop job from queue (blocking).

        Args:
            queue_name: Name of the queue
            timeout: Timeout in seconds

        Returns:
            Job data or None if timeout
        """
        await self.connect()

        result = await self.client.blpop(f"queue:{queue_name}", timeout=timeout)

        if result:
            _, job_json = result
            job_data = json.loads(job_json)

            # Update queue size metric
            size = await self.client.llen(f"queue:{queue_name}")
            queue_size.labels(queue_name=queue_name).set(size)

            logger.debug(
                "job_dequeued",
                job_id=job_data["job_id"],
                queue=queue_name,
                queue_size=size
            )

            return job_data

        return None

    async def move_to_dlq(self, queue_name: str, job_data: Dict[str, Any], error: str):
        """
        Move failed job to dead-letter queue.

        Args:
            queue_name: Original queue name
            job_data: Job data
            error: Error message
        """
        await self.connect()

        dlq_entry = {
            **job_data,
            "error": error,
            "failed_at": datetime.utcnow().isoformat()
        }

        await self.client.rpush(f"dlq:{queue_name}", json.dumps(dlq_entry))

        logger.error(
            "job_moved_to_dlq",
            job_id=job_data["job_id"],
            queue=queue_name,
            error=error
        )

    async def retry_job(self, queue_name: str, job_data: Dict[str, Any], max_retries: int = 3) -> bool:
        """
        Retry a failed job.

        Args:
            queue_name: Queue name
            job_data: Job data
            max_retries: Maximum retry attempts

        Returns:
            True if job was requeued, False if max retries reached
        """
        await self.connect()

        retry_count = job_data.get("retry_count", 0) + 1

        if retry_count <= max_retries:
            job_data["retry_count"] = retry_count
            job_data["retried_at"] = datetime.utcnow().isoformat()

            await self.client.rpush(f"queue:{queue_name}", json.dumps(job_data))

            logger.info(
                "job_retried",
                job_id=job_data["job_id"],
                queue=queue_name,
                retry_count=retry_count
            )

            return True
        else:
            logger.warning(
                "max_retries_exceeded",
                job_id=job_data["job_id"],
                queue=queue_name,
                retry_count=retry_count
            )
            return False

    async def get_queue_size(self, queue_name: str) -> int:
        """Get current queue size."""
        await self.connect()
        return await self.client.llen(f"queue:{queue_name}")

    async def get_dlq_size(self, queue_name: str) -> int:
        """Get dead-letter queue size."""
        await self.connect()
        return await self.client.llen(f"dlq:{queue_name}")

    async def peek_dlq(self, queue_name: str, limit: int = 10) -> list:
        """Peek at failed jobs in DLQ."""
        await self.connect()
        jobs = await self.client.lrange(f"dlq:{queue_name}", 0, limit - 1)
        return [json.loads(job) for job in jobs]


# Global queue instance
queue = RedisQueue()
