"""Twitter/X adapter using Tweepy (API v2 + v1.1 for media uploads).

Uses:
  - Twitter API v1.1 (via tweepy.API) for media_upload (images/video).
  - Twitter API v2 (via tweepy.Client) for create_tweet.

tweepy is synchronous — callers should run this in an executor to avoid
blocking the asyncio event loop (already handled in publish.py).

Required env vars:
  TWITTER_API_KEY
  TWITTER_API_SECRET
  TWITTER_ACCESS_TOKEN
  TWITTER_ACCESS_SECRET
"""

import os

import tweepy


def post_to_twitter(text: str, media_files: list[dict]) -> dict:
    """Post a tweet, optionally with attached media.

    Args:
        text: Tweet text (max 280 characters — enforced by formatter).
        media_files: List of downloaded attachment dicts from utils.media.
                     Pass an empty list for text-only tweets.

    Returns:
        A dict with key 'id' (the new tweet's ID string).

    Raises:
        EnvironmentError: If any Twitter env vars are missing.
        tweepy.TweepyException: On API errors (rate limit, auth failure, etc.).
    """
    api_key = os.getenv("TWITTER_API_KEY")
    api_secret = os.getenv("TWITTER_API_SECRET")
    access_token = os.getenv("TWITTER_ACCESS_TOKEN")
    access_secret = os.getenv("TWITTER_ACCESS_SECRET")

    if not all([api_key, api_secret, access_token, access_secret]):
        raise EnvironmentError(
            "All four TWITTER_* env vars must be set in your .env file: "
            "TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET"
        )

    # v2 client for tweet creation
    client = tweepy.Client(
        consumer_key=api_key,
        consumer_secret=api_secret,
        access_token=access_token,
        access_token_secret=access_secret,
    )

    media_ids: list[str] = []

    if media_files:
        # v1.1 API for media upload (v2 doesn't support media upload directly)
        auth = tweepy.OAuth1UserHandler(
            api_key, api_secret, access_token, access_secret
        )
        api_v1 = tweepy.API(auth)
        media_ids = [
            str(api_v1.media_upload(mf["path"]).media_id)
            for mf in media_files
        ]

    response = client.create_tweet(
        text=text,
        media_ids=media_ids if media_ids else None,
    )
    return {"id": response.data["id"]}
