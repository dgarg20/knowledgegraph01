"""Agent-Ingest: Download audio and upload to MinIO."""

import os
import yt_dlp
from pathlib import Path
from tenacity import retry, stop_after_attempt, wait_exponential
from src.shared.queue import queue
from src.shared.storage import storage
from src.shared.observability import logger, videos_ingested


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=60),
    reraise=True
)
async def ingest_video(payload: dict):
    """
    Download audio from YouTube and upload to MinIO.

    Args:
        payload: Job payload with video_id, url, title
    """
    video_id = payload['video_id']
    url = payload['url']
    title = payload.get('title', 'Unknown')

    logger.info("ingest_started", video_id=video_id, url=url)

    # Check if already ingested
    audio_key = f"audio/{video_id}.m4a"
    if storage.object_exists(audio_key):
        logger.info("video_already_ingested", video_id=video_id)
        # Still enqueue ASR job
        await queue.enqueue('asr', {
            'video_id': video_id,
            'audio_key': audio_key
        })
        return

    # Create temp directory
    temp_dir = Path("/tmp/kg-ingest")
    temp_dir.mkdir(parents=True, exist_ok=True)

    output_path = str(temp_dir / f"{video_id}.m4a")

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': output_path,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'm4a',
        }],
        'quiet': True,
        'no_warnings': True
    }

    try:
        # Download audio
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Upload to MinIO
        storage.upload_file(output_path, audio_key)

        # Cleanup local file
        if os.path.exists(output_path):
            os.remove(output_path)

        videos_ingested.inc()

        logger.info("ingest_completed", video_id=video_id, audio_key=audio_key)

        # Enqueue ASR job
        await queue.enqueue('asr', {
            'video_id': video_id,
            'audio_key': audio_key
        })

    except Exception as e:
        # Cleanup on error
        if os.path.exists(output_path):
            os.remove(output_path)

        logger.error("ingest_failed", video_id=video_id, error=str(e))
        raise
