"""TikTok adapter using the Content Posting API v2.

Flow:
  1. Initialize an upload session (POST /v2/post/publish/video/init/).
  2. Upload the video binary to the signed upload URL (PUT).
  3. Return the publish_id for tracking.

Required env vars:
  TIKTOK_ACCESS_TOKEN — OAuth 2.0 access token with video.publish scope.

Note: For photo posts use the /v2/post/publish/content/init/ endpoint with
      source_type "PHOTO" — extend this adapter as needed.
"""

import os

import httpx

TIKTOK_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"


async def post_to_tiktok(text: str, media_files: list[dict]) -> dict:
    """Post a video to TikTok.

    Args:
        text: Post title/caption (max 2200 characters — enforced by formatter).
        media_files: List of downloaded attachment dicts from utils.media.

    Returns:
        A dict with key 'publish_id'.

    Raises:
        ValueError: If no media files are provided.
        EnvironmentError: If TIKTOK_ACCESS_TOKEN is not set.
        httpx.HTTPStatusError: If the TikTok API returns a non-2xx status.
    """
    if not media_files:
        raise ValueError("TikTok requires at least one video attachment.")

    access_token = os.getenv("TIKTOK_ACCESS_TOKEN")
    if not access_token:
        raise EnvironmentError(
            "TIKTOK_ACCESS_TOKEN must be set in your .env file."
        )

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }

    video_path = media_files[0]["path"]
    video_size = os.path.getsize(video_path)

    async with httpx.AsyncClient(timeout=120.0) as client:
        # Step 1: Initialize the upload session
        init_res = await client.post(
            TIKTOK_INIT_URL,
            headers=headers,
            json={
                "post_info": {
                    "title": text,
                    "privacy_level": "PUBLIC_TO_EVERYONE",
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": video_size,
                    "chunk_size": video_size,
                    "total_chunk_count": 1,
                },
            },
        )
        init_res.raise_for_status()
        init_data = init_res.json()["data"]

        # Step 2: Upload video binary to the signed URL
        with open(video_path, "rb") as f:
            video_bytes = f.read()

        upload_res = await client.put(
            init_data["upload_url"],
            content=video_bytes,
            headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(video_size),
                "Content-Range": f"bytes 0-{video_size - 1}/{video_size}",
            },
        )
        upload_res.raise_for_status()

        return {"publish_id": init_data["publish_id"]}
