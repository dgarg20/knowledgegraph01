"""Agent-ASR: Audio transcription using Whisper."""

import os
import json
import whisper
from pathlib import Path
from src.shared.queue import queue
from src.shared.storage import storage
from src.shared.config import settings
from src.shared.observability import logger, transcripts_created


# Load Whisper model
model = None


def get_model():
    """Lazy load Whisper model."""
    global model
    if model is None:
        logger.info("loading_whisper_model", model_name=settings.whisper_model)
        model = whisper.load_model(settings.whisper_model)
        logger.info("whisper_model_loaded")
    return model


async def transcribe_audio(payload: dict):
    """
    Transcribe audio to JSONL transcript.

    Args:
        payload: Job payload with video_id, audio_key
    """
    video_id = payload['video_id']
    audio_key = payload['audio_key']

    logger.info("transcription_started", video_id=video_id, audio_key=audio_key)

    # Check if already transcribed
    transcript_key = f"transcripts/{video_id}.jsonl"
    if storage.object_exists(transcript_key):
        logger.info("transcript_already_exists", video_id=video_id)
        # Still enqueue NLP job
        await queue.enqueue('nlp', {
            'video_id': video_id,
            'transcript_key': transcript_key
        })
        return

    # Create temp directory
    temp_dir = Path("/tmp/kg-asr")
    temp_dir.mkdir(parents=True, exist_ok=True)

    local_audio = str(temp_dir / f"{video_id}.m4a")
    local_transcript = str(temp_dir / f"{video_id}.jsonl")

    try:
        # Download audio from MinIO
        storage.download_file(audio_key, local_audio)

        # Transcribe with Whisper
        whisper_model = get_model()
        result = whisper_model.transcribe(local_audio, verbose=False)

        # Convert to JSONL
        transcript_lines = []
        for i, segment in enumerate(result['segments']):
            transcript_lines.append(json.dumps({
                "video_id": video_id,
                "speaker": "Unknown",  # TODO: Add speaker diarization
                "start": segment['start'],
                "end": segment['end'],
                "text": segment['text'].strip(),
                "seq": i
            }))

        # Write to local file
        Path(local_transcript).write_text("\n".join(transcript_lines))

        # Upload to MinIO
        storage.upload_file(local_transcript, transcript_key)

        # Cleanup
        if os.path.exists(local_audio):
            os.remove(local_audio)
        if os.path.exists(local_transcript):
            os.remove(local_transcript)

        transcripts_created.inc()

        logger.info(
            "transcription_completed",
            video_id=video_id,
            segments=len(result['segments']),
            transcript_key=transcript_key
        )

        # Enqueue NLP job
        await queue.enqueue('nlp', {
            'video_id': video_id,
            'transcript_key': transcript_key
        })

    except Exception as e:
        # Cleanup on error
        for path in [local_audio, local_transcript]:
            if os.path.exists(path):
                os.remove(path)

        logger.error("transcription_failed", video_id=video_id, error=str(e))
        raise
