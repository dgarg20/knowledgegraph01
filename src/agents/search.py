"""Agent-Search: YouTube discovery and job enqueueing."""

import yt_dlp
import click
from typing import Optional
from src.shared.queue import queue
from src.shared.observability import logger


async def search_youtube(query: str, max_results: int = 50):
    """
    Search YouTube and enqueue ingest jobs.

    Args:
        query: Search query
        max_results: Maximum number of results
    """
    logger.info("youtube_search_started", query=query, max_results=max_results)

    ydl_opts = {
        'quiet': True,
        'extract_flat': True,
        'force_generic_extractor': True,
        'no_warnings': True
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(f"ytsearch{max_results}:{query}", download=False)

            if 'entries' in result:
                for entry in result['entries']:
                    if entry:
                        video_id = entry.get('id')
                        url = entry.get('url') or f"https://youtube.com/watch?v={video_id}"
                        title = entry.get('title', 'Unknown')

                        await queue.enqueue('ingest', {
                            'video_id': video_id,
                            'url': url,
                            'title': title
                        })

                        logger.info("job_enqueued", video_id=video_id, title=title)

        logger.info("youtube_search_completed", query=query, videos_found=len(result.get('entries', [])))

    except Exception as e:
        logger.error("youtube_search_failed", query=query, error=str(e))
        raise


async def search_channel(channel_url: str):
    """
    Extract all videos from a YouTube channel.

    Args:
        channel_url: YouTube channel URL
    """
    logger.info("channel_search_started", channel=channel_url)

    ydl_opts = {
        'quiet': True,
        'extract_flat': True,
        'no_warnings': True
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(channel_url, download=False)

            if 'entries' in result:
                for entry in result['entries']:
                    if entry:
                        video_id = entry.get('id')
                        url = entry.get('url') or f"https://youtube.com/watch?v={video_id}"
                        title = entry.get('title', 'Unknown')

                        await queue.enqueue('ingest', {
                            'video_id': video_id,
                            'url': url,
                            'title': title
                        })

        logger.info("channel_search_completed", channel=channel_url, videos_found=len(result.get('entries', [])))

    except Exception as e:
        logger.error("channel_search_failed", channel=channel_url, error=str(e))
        raise


async def search_playlist(playlist_url: str):
    """
    Extract all videos from a YouTube playlist.

    Args:
        playlist_url: YouTube playlist URL
    """
    logger.info("playlist_search_started", playlist=playlist_url)

    ydl_opts = {
        'quiet': True,
        'extract_flat': True,
        'no_warnings': True
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(playlist_url, download=False)

            if 'entries' in result:
                for entry in result['entries']:
                    if entry:
                        video_id = entry.get('id')
                        url = entry.get('url') or f"https://youtube.com/watch?v={video_id}"
                        title = entry.get('title', 'Unknown')

                        await queue.enqueue('ingest', {
                            'video_id': video_id,
                            'url': url,
                            'title': title
                        })

        logger.info("playlist_search_completed", playlist=playlist_url, videos_found=len(result.get('entries', [])))

    except Exception as e:
        logger.error("playlist_search_failed", playlist=playlist_url, error=str(e))
        raise


# CLI Interface
@click.group()
def cli():
    """YouTube search and ingestion CLI."""
    pass


@cli.command()
@click.option('--query', required=True, help='Search query')
@click.option('--max-results', default=50, help='Maximum number of results')
def search(query: str, max_results: int):
    """Search YouTube by query."""
    import asyncio
    asyncio.run(search_youtube(query, max_results))


@cli.command()
@click.option('--url', required=True, help='Channel URL')
def channel(url: str):
    """Extract videos from a YouTube channel."""
    import asyncio
    asyncio.run(search_channel(url))


@cli.command()
@click.option('--url', required=True, help='Playlist URL')
def playlist(url: str):
    """Extract videos from a YouTube playlist."""
    import asyncio
    asyncio.run(search_playlist(url))


if __name__ == '__main__':
    cli()
