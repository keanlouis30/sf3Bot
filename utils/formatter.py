"""Per-platform text formatting utilities."""

PLATFORM_LIMITS: dict[str, int] = {
    "instagram": 2200,
    "tiktok": 2200,
    "twitter": 280,
}


def format_for_platform(text: str, platform: str) -> str:
    """Trim text to the platform's character limit.

    If text exceeds the limit, it is truncated and '...' is appended so
    the final string is exactly at the limit.
    """
    limit = PLATFORM_LIMITS.get(platform, 280)
    if len(text) > limit:
        return text[: limit - 3] + "..."
    return text
