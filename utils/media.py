import asyncio
import tempfile
from pathlib import Path

import httpx

# Use the system temp directory — works on both Windows and Linux
TEMP_DIR = Path(tempfile.gettempdir()) / "discord_publisher"
TEMP_DIR.mkdir(parents=True, exist_ok=True)


async def download_attachments(attachments) -> list[dict]:
    """Download all attachments from a Discord message to a temp directory.

    Returns a list of dicts with keys: path, content_type, filename, size.
    """
    files = []
    async with httpx.AsyncClient() as client:
        for attachment in attachments:
            response = await client.get(attachment.url)
            response.raise_for_status()
            filepath = TEMP_DIR / attachment.filename
            filepath.write_bytes(response.content)
            files.append(
                {
                    "path": str(filepath),
                    "content_type": attachment.content_type,
                    "filename": attachment.filename,
                    "size": attachment.size,
                }
            )
    return files
