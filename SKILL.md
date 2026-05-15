---
name: discord-to-social-publisher
description: Build a Discord bot in Python that reads draft posts (text + images) from a designated channel and cross-posts them to TikTok, Instagram, Twitter/X, and other social platforms via their APIs. Use this skill when the user wants to publish social media content from Discord, automate cross-posting, or build a content pipeline where Discord is the drafting interface.
---

# Discord → Social Media Publisher (Python)

A bot that turns a Discord channel into a publishing dashboard. Write a draft, attach your images, run a command — and the bot posts to TikTok, Instagram, Twitter/X, and more simultaneously.

---

## Concept

Content creators often draft posts in chat before publishing. This bot makes Discord the single place where drafts live, then handles the per-platform formatting and API calls automatically. The flow:

```
Discord channel (draft message + image attachments)
        ↓
Bot reads content on command or trigger (/publish slash command or 🚀 reaction)
        ↓
Adapter layer formats text + media per platform
        ↓
Posts to: TikTok · Instagram · Twitter/X · (extensible)
        ↓
Bot replies in Discord with confirmation + post links
```

The bot is non-destructive — it never deletes or edits your draft. It only reads and publishes.

---

## How to Build It

### 1. Project Structure

```
discord-social-publisher/
├── bot/
│   ├── main.py               # Entry point, bot init
│   └── commands/
│       └── publish.py        # /publish slash command + reaction listener
├── platforms/
│   ├── instagram.py          # Meta Graph API adapter
│   ├── tiktok.py             # TikTok Content Posting API adapter
│   └── twitter.py            # Twitter API v2 adapter
├── utils/
│   ├── media.py              # Download Discord attachments
│   └── formatter.py          # Adapt draft text per platform
├── .env                      # API keys (never commit)
└── requirements.txt
```

**requirements.txt**
```
discord.py==2.3.2
python-dotenv==1.0.0
httpx==0.27.0
tweepy==4.14.0
cloudinary==1.39.0
```

### 2. Discord Bot Setup

Use `discord.py` v2 with app commands (slash commands). Enable `MESSAGE_CONTENT` and `GUILD_MESSAGES` intents in the Discord Developer Portal under your bot's settings.

```python
# bot/main.py
import asyncio
import os
import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.guild_messages = True

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Logged in as {bot.user} — slash commands synced")

async def main():
    async with bot:
        await bot.load_extension("bot.commands.publish")
        await bot.start(os.getenv("DISCORD_TOKEN"))

if __name__ == "__main__":
    asyncio.run(main())
```

**Trigger options (pick one or both):**
- **Slash command** — User runs `/publish` in the draft channel → bot reads the most recent non-bot message
- **Reaction trigger** — User reacts with 🚀 → bot treats that specific message as the draft to publish

### 3. Reading the Draft

When triggered, the bot fetches the target message and extracts `message.content` (text) and `message.attachments` (images/video).

```python
# utils/media.py
import httpx
from pathlib import Path

TEMP_DIR = Path("/tmp/discord_publisher")
TEMP_DIR.mkdir(exist_ok=True)

async def download_attachments(attachments) -> list[dict]:
    """Download all attachments from a Discord message to /tmp."""
    files = []
    async with httpx.AsyncClient() as client:
        for attachment in attachments:
            response = await client.get(attachment.url)
            filepath = TEMP_DIR / attachment.filename
            filepath.write_bytes(response.content)
            files.append({
                "path": str(filepath),
                "content_type": attachment.content_type,
                "filename": attachment.filename,
                "size": attachment.size,
            })
    return files
```

### 4. Platform Adapters

Each adapter receives `text: str` and `media_files: list[dict]` and handles its own auth and upload logic.

#### Instagram (Meta Graph API)

Requires: Facebook Business account, Instagram Professional account, approved Graph API app with `instagram_content_publish` permission.

Flow: upload image to a public host → create media container → publish.

```python
# platforms/instagram.py
import os
import httpx
import cloudinary
import cloudinary.uploader

cloudinary.config(cloudinary_url=os.getenv("CLOUDINARY_URL"))

async def post_to_instagram(text: str, media_files: list[dict]) -> dict:
    ig_user_id = os.getenv("IG_USER_ID")
    access_token = os.getenv("IG_ACCESS_TOKEN")
    base_url = f"https://graph.facebook.com/v19.0/{ig_user_id}"

    # Instagram requires a public URL — upload to Cloudinary first
    upload_result = cloudinary.uploader.upload(media_files[0]["path"])
    public_url = upload_result["secure_url"]

    async with httpx.AsyncClient() as client:
        # Step 1: Create media container
        container_res = await client.post(
            f"{base_url}/media",
            data={
                "image_url": public_url,
                "caption": text,
                "access_token": access_token,
            }
        )
        container = container_res.json()

        # Step 2: Publish the container
        publish_res = await client.post(
            f"{base_url}/media_publish",
            data={
                "creation_id": container["id"],
                "access_token": access_token,
            }
        )
        return publish_res.json()
```

> **Note:** Instagram requires images at a public URL — local file paths won't work. Cloudinary's free tier handles this fine.

#### TikTok (Content Posting API)

Requires: TikTok Developer app with `video.publish` scope approved. For photo posts, use the `/photo/` endpoint instead.

```python
# platforms/tiktok.py
import os
import httpx

async def post_to_tiktok(text: str, media_files: list[dict]) -> dict:
    access_token = os.getenv("TIKTOK_ACCESS_TOKEN")
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }

    video_path = media_files[0]["path"]
    video_size = os.path.getsize(video_path)

    async with httpx.AsyncClient() as client:
        # Step 1: Initialize the upload session
        init_res = await client.post(
            "https://open.tiktokapis.com/v2/post/publish/video/init/",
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
                }
            }
        )
        init_data = init_res.json()["data"]

        # Step 2: Upload video binary to the signed URL
        with open(video_path, "rb") as f:
            video_bytes = f.read()

        await client.put(
            init_data["upload_url"],
            content=video_bytes,
            headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(video_size),
                "Content-Range": f"bytes 0-{video_size - 1}/{video_size}",
            }
        )

        return {"publish_id": init_data["publish_id"]}
```

#### Twitter/X (API v2)

Requires: Twitter Developer account, OAuth 1.0a app keys with `tweet.write` and `media.write` permissions.

```python
# platforms/twitter.py
import os
import tweepy

def post_to_twitter(text: str, media_files: list[dict]) -> dict:
    # tweepy is synchronous — caller should run this in an executor
    client = tweepy.Client(
        consumer_key=os.getenv("TWITTER_API_KEY"),
        consumer_secret=os.getenv("TWITTER_API_SECRET"),
        access_token=os.getenv("TWITTER_ACCESS_TOKEN"),
        access_token_secret=os.getenv("TWITTER_ACCESS_SECRET"),
    )

    # Media upload requires v1.1 API
    auth = tweepy.OAuth1UserHandler(
        os.getenv("TWITTER_API_KEY"),
        os.getenv("TWITTER_API_SECRET"),
        os.getenv("TWITTER_ACCESS_TOKEN"),
        os.getenv("TWITTER_ACCESS_SECRET"),
    )
    api_v1 = tweepy.API(auth)

    media_ids = [
        str(api_v1.media_upload(mf["path"]).media_id)
        for mf in media_files
    ]

    response = client.create_tweet(text=text, media_ids=media_ids or None)
    return {"id": response.data["id"]}
```

### 5. The Publish Command

```python
# bot/commands/publish.py
import asyncio
import discord
from discord import app_commands
from discord.ext import commands

from utils.media import download_attachments
from utils.formatter import format_for_platform
from platforms.instagram import post_to_instagram
from platforms.tiktok import post_to_tiktok
from platforms.twitter import post_to_twitter


class PublishCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="publish", description="Publish the latest draft to all social platforms")
    async def publish(self, interaction: discord.Interaction):
        await interaction.response.defer()

        # Find the most recent non-bot message in the channel
        messages = [m async for m in interaction.channel.history(limit=20)]
        draft = next((m for m in messages if not m.author.bot), None)

        if not draft:
            await interaction.followup.send("❌ No draft found in this channel.")
            return

        media_files = await download_attachments(draft.attachments)
        results = await self._publish_to_all(draft.content, media_files)

        summary = "\n".join(f"**{name}**: {status}" for name, status in results.items())
        await interaction.followup.send(f"📤 Publish complete:\n{summary}")

    @commands.Cog.listener()
    async def on_reaction_add(self, reaction: discord.Reaction, user: discord.User):
        """React with 🚀 on any message to publish it directly."""
        if str(reaction.emoji) != "🚀" or user.bot:
            return

        draft = reaction.message
        media_files = await download_attachments(draft.attachments)
        results = await self._publish_to_all(draft.content, media_files)

        summary = "\n".join(f"**{name}**: {status}" for name, status in results.items())
        await draft.channel.send(f"📤 Published (triggered by {user.mention}):\n{summary}")

    async def _publish_to_all(self, text: str, media_files: list[dict]) -> dict:
        results = {}

        # Async platforms
        async_platforms = [
            ("Instagram", post_to_instagram, "instagram"),
            ("TikTok", post_to_tiktok, "tiktok"),
        ]
        for name, fn, platform_key in async_platforms:
            try:
                formatted = format_for_platform(text, platform_key)
                result = await fn(formatted, media_files)
                results[name] = f"✅ Posted (id: {result.get('id') or result.get('publish_id')})"
            except Exception as e:
                results[name] = f"❌ {e}"

        # Twitter is sync — run in thread pool to avoid blocking
        try:
            formatted = format_for_platform(text, "twitter")
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, post_to_twitter, formatted, media_files)
            results["Twitter"] = f"✅ Posted (id: {result['id']})"
        except Exception as e:
            results["Twitter"] = f"❌ {e}"

        return results


async def setup(bot):
    await bot.add_cog(PublishCog(bot))
```

### 6. Text Formatter

```python
# utils/formatter.py

PLATFORM_LIMITS = {
    "instagram": 2200,
    "tiktok": 2200,
    "twitter": 280,
}

def format_for_platform(text: str, platform: str) -> str:
    """Trim text to platform character limit."""
    limit = PLATFORM_LIMITS.get(platform, 280)
    if len(text) > limit:
        return text[:limit - 3] + "..."
    return text
```

Call this inside `_publish_to_all` before passing text to each adapter — already wired in above.

### 7. Environment Variables

```env
# Discord
DISCORD_TOKEN=

# Instagram
IG_USER_ID=
IG_ACCESS_TOKEN=

# TikTok
TIKTOK_ACCESS_TOKEN=
TIKTOK_CLIENT_KEY=

# Twitter/X
TWITTER_API_KEY=
TWITTER_API_SECRET=
TWITTER_ACCESS_TOKEN=
TWITTER_ACCESS_SECRET=

# Media host (Cloudinary free tier works)
CLOUDINARY_URL=cloudinary://api_key:api_secret@cloud_name
```

### 8. Running the Bot

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m bot.main
```

---

## API Approval Checklist

| Platform | What you need | Time to approval |
|---|---|---|
| Instagram | Meta for Developers app + `instagram_content_publish` permission | 1–5 days |
| TikTok | TikTok for Developers app + Content Posting API access | 3–7 days |
| Twitter/X | Developer Portal app + Basic tier ($100/mo) or Free (limited posts) | Immediate |

---

## Skills Required

Install these into Antigravity before starting:

```bash
# Social platform content awareness — per-platform formatting rules
npx skillsadd coreyhaines31/marketingskills/social-content --agent antigravity

# Copywriting — adapt draft text per platform (limits, hashtag style, tone)
npx skillsadd coreyhaines31/marketingskills/copywriting --agent antigravity

# Systematic debugging — diagnose OAuth failures, media upload errors, rate limits
npx skillsadd obra/superpowers/systematic-debugging --agent antigravity

# Writing plans — plan steps before coding (5 moving parts here)
npx skillsadd obra/superpowers/writing-plans --agent antigravity

# MCP builder — optional: expose /publish as an MCP tool for other agents
npx skillsadd anthropics/skills/mcp-builder --agent antigravity
```

### Why each skill matters here

- **social-content** — Instagram captions, TikTok titles, and tweets have different length limits, hashtag norms, and audience expectations. The agent needs this to format drafts correctly per platform without you specifying every rule.
- **copywriting** — Your Discord draft is raw. This skill helps the agent adapt it for each platform's voice without losing your original intent.
- **systematic-debugging** — OAuth flows and media upload APIs fail in non-obvious ways (expired tokens, wrong scopes, content-type mismatches). This keeps the agent methodical when something breaks.
- **writing-plans** — This bot has 5 moving parts: Discord listener, media downloader, 3 platform adapters. Planning before coding avoids the agent building things in the wrong order.
- **mcp-builder** — Optional: if you later want to call `/publish` from other agents or from Claude directly as a tool.

---

## Extending the Bot

- **Scheduling** — Add `APScheduler` or `Celery` to queue posts at a specific time; add a `--at` argument to `/publish`
- **Platform toggle** — `/publish --platforms ig,tiktok` to choose which platforms receive the post per publish
- **Draft preview** — Bot sends a formatted embed preview and waits for a ✅ button click before publishing
- **Thread support** — Parse multi-message Discord threads as a carousel post on Instagram or a thread on Twitter
- **Threads (Meta)** — Same Graph API as Instagram, different endpoint (`/threads` instead of `/media`)
- **LinkedIn** — LinkedIn Marketing API follows the same upload-then-publish pattern as Instagram
