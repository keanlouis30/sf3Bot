"""Instagram adapter using the Meta Graph API v19.0.

Flow:
  1. Upload image to Cloudinary (Instagram requires a public URL).
  2. Create a media container via POST /{ig_user_id}/media.
  3. Publish the container via POST /{ig_user_id}/media_publish.

Required env vars:
  IG_USER_ID        — Your Instagram Professional account's user ID.
  IG_ACCESS_TOKEN   — Long-lived access token with instagram_content_publish scope.
  CLOUDINARY_URL    — Full Cloudinary URL (cloudinary://key:secret@cloud_name).
"""

import os

import cloudinary
import cloudinary.uploader
import httpx

cloudinary.config(cloudinary_url=os.getenv("CLOUDINARY_URL"))

GRAPH_API_VERSION = "v19.0"


async def post_to_instagram(text: str, media_files: list[dict]) -> dict:
    """Post a photo with caption to Instagram.

    Args:
        text: Caption text (max 2200 characters — enforced by formatter).
        media_files: List of downloaded attachment dicts from utils.media.

    Returns:
        The JSON response from the media_publish endpoint.

    Raises:
        ValueError: If no media files are provided (Instagram requires at least one image).
        httpx.HTTPStatusError: If the Graph API returns a non-2xx status.
    """
    if not media_files:
        raise ValueError("Instagram requires at least one image attachment.")

    ig_user_id = os.getenv("IG_USER_ID")
    access_token = os.getenv("IG_ACCESS_TOKEN")

    if not ig_user_id or not access_token:
        raise EnvironmentError(
            "IG_USER_ID and IG_ACCESS_TOKEN must be set in your .env file."
        )

    base_url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{ig_user_id}"

    # Instagram requires a public URL — upload to Cloudinary first
    upload_result = cloudinary.uploader.upload(media_files[0]["path"])
    public_url: str = upload_result["secure_url"]

    async with httpx.AsyncClient() as client:
        # Step 1: Create media container
        container_res = await client.post(
            f"{base_url}/media",
            data={
                "image_url": public_url,
                "caption": text,
                "access_token": access_token,
            },
        )
        container_res.raise_for_status()
        container = container_res.json()

        # Step 2: Publish the container
        publish_res = await client.post(
            f"{base_url}/media_publish",
            data={
                "creation_id": container["id"],
                "access_token": access_token,
            },
        )
        publish_res.raise_for_status()
        return publish_res.json()
