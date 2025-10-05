"""Worker pool for processing jobs from Redis queues."""

import asyncio
import signal
from typing import Callable, Dict, Any
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from src.shared.queue import queue
from src.shared.observability import logger, job_duration, job_count


# Shutdown event
shutdown_event = asyncio.Event()


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.info("shutdown_signal_received", signal=signum)
    shutdown_event.set()


# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


class Worker:
    """Generic worker that processes jobs from a queue."""

    def __init__(self, queue_name: str, handler: Callable, worker_id: int, max_retries: int = 3):
        self.queue_name = queue_name
        self.handler = handler
        self.worker_id = worker_id
        self.max_retries = max_retries
        self.processed_count = 0
        self.failed_count = 0

    async def process_job(self, job_data: Dict[str, Any]):
        """Process a single job with retry logic."""
        job_id = job_data.get("job_id", "unknown")

        try:
            with job_duration.labels(agent=self.queue_name, status="running").time():
                await self.handler(job_data["payload"])

            job_count.labels(agent=self.queue_name, status="success").inc()
            self.processed_count += 1

            logger.info(
                "job_completed",
                job_id=job_id,
                queue=self.queue_name,
                worker_id=self.worker_id,
                processed_count=self.processed_count
            )

        except Exception as e:
            self.failed_count += 1
            job_count.labels(agent=self.queue_name, status="failure").inc()

            logger.error(
                "job_failed",
                job_id=job_id,
                queue=self.queue_name,
                worker_id=self.worker_id,
                error=str(e),
                failed_count=self.failed_count
            )

            # Try to retry
            retry_success = await queue.retry_job(self.queue_name, job_data, self.max_retries)

            # If max retries exceeded, move to DLQ
            if not retry_success:
                await queue.move_to_dlq(self.queue_name, job_data, str(e))

    async def run(self):
        """Run worker loop."""
        logger.info(
            "worker_started",
            queue=self.queue_name,
            worker_id=self.worker_id
        )

        while not shutdown_event.is_set():
            try:
                # Dequeue job with timeout
                job_data = await queue.dequeue(self.queue_name, timeout=5)

                if job_data:
                    await self.process_job(job_data)
                else:
                    # No job available, continue loop
                    await asyncio.sleep(1)

            except Exception as e:
                logger.error(
                    "worker_error",
                    queue=self.queue_name,
                    worker_id=self.worker_id,
                    error=str(e)
                )
                await asyncio.sleep(5)  # Back off on error

        logger.info(
            "worker_stopped",
            queue=self.queue_name,
            worker_id=self.worker_id,
            processed=self.processed_count,
            failed=self.failed_count
        )


async def start_worker_pool(queue_name: str, handler: Callable, num_workers: int, max_retries: int = 3):
    """
    Start a pool of workers for a queue.

    Args:
        queue_name: Name of the queue to process
        handler: Async function to handle job payload
        num_workers: Number of workers to start
        max_retries: Maximum retry attempts per job
    """
    workers = [
        Worker(queue_name, handler, worker_id=i, max_retries=max_retries)
        for i in range(num_workers)
    ]

    logger.info(
        "worker_pool_started",
        queue=queue_name,
        num_workers=num_workers
    )

    tasks = [asyncio.create_task(worker.run()) for worker in workers]

    try:
        await asyncio.gather(*tasks)
    except Exception as e:
        logger.error("worker_pool_error", queue=queue_name, error=str(e))
    finally:
        logger.info("worker_pool_stopped", queue=queue_name)


async def run_multiple_pools(pool_configs: list):
    """
    Run multiple worker pools concurrently.

    Args:
        pool_configs: List of dicts with keys: queue_name, handler, num_workers
    """
    tasks = [
        asyncio.create_task(
            start_worker_pool(
                config["queue_name"],
                config["handler"],
                config.get("num_workers", 2),
                config.get("max_retries", 3)
            )
        )
        for config in pool_configs
    ]

    try:
        await asyncio.gather(*tasks)
    finally:
        await queue.disconnect()
