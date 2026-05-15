"""Discord publish command and reaction listener.

Exposes:
  /publish  — slash command that reads the most recent non-bot message in
              the channel and cross-posts it to all configured platforms.

  🚀 reaction — reacting to any message with 🚀 publishes that specific
                message (useful for picking an older draft).
"""

import asyncio
import logging

import discord
from discord import app_commands
from discord.ext import commands

from platforms.instagram import post_to_instagram
from platforms.tiktok import post_to_tiktok
from platforms.twitter import post_to_twitter
from utils.formatter import format_for_platform
from utils.media import download_attachments

log = logging.getLogger(__name__)

PUBLISH_EMOJI = "🚀"

# Platform configuration — disable a platform by removing it from this list
ASYNC_PLATFORMS = [
    ("Instagram", post_to_instagram, "instagram"),
    ("TikTok", post_to_tiktok, "tiktok"),
]


def _build_summary_embed(results: dict[str, str]) -> discord.Embed:
    """Build a Discord embed summarising publish results per platform."""
    embed = discord.Embed(
        title="📤 Publish Results",
        color=discord.Color.blurple(),
    )
    for platform, status in results.items():
        embed.add_field(name=platform, value=status, inline=False)
    return embed


class PublishCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ------------------------------------------------------------------
    # /publish slash command
    # ------------------------------------------------------------------

    @app_commands.command(
        name="publish",
        description="Cross-post the latest draft in this channel to all social platforms",
    )
    async def publish(self, interaction: discord.Interaction) -> None:
        """Read the most recent non-bot message and publish it everywhere."""
        await interaction.response.defer(thinking=True)

        # Find the most recent non-bot message in the channel
        draft: discord.Message | None = None
        async for message in interaction.channel.history(limit=20):
            if not message.author.bot:
                draft = message
                break

        if draft is None:
            await interaction.followup.send(
                "❌ No draft found in this channel. Send a message with your content first."
            )
            return

        await interaction.followup.send(
            f"🔍 Found draft from **{draft.author.display_name}** — publishing now…"
        )

        results = await self._publish_to_all(draft.content, draft.attachments)
        embed = _build_summary_embed(results)
        await interaction.followup.send(embed=embed)

    # ------------------------------------------------------------------
    # 🚀 reaction trigger
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_reaction_add(
        self, reaction: discord.Reaction, user: discord.User
    ) -> None:
        """React with 🚀 on any message to publish that specific draft."""
        if str(reaction.emoji) != PUBLISH_EMOJI or user.bot:
            return

        draft = reaction.message
        await draft.channel.send(
            f"🔍 Publishing draft from **{draft.author.display_name}** "
            f"(triggered by {user.mention})…"
        )

        results = await self._publish_to_all(draft.content, draft.attachments)
        embed = _build_summary_embed(results)
        await draft.channel.send(embed=embed)

    # ------------------------------------------------------------------
    # Internal: fan-out to all platforms
    # ------------------------------------------------------------------

    async def _publish_to_all(
        self,
        text: str,
        attachments,
    ) -> dict[str, str]:
        """Download media once, then publish to all platforms concurrently.

        Returns a dict mapping platform name → status string.
        """
        results: dict[str, str] = {}

        # Download attachments to temp dir (shared across all adapters)
        try:
            media_files = await download_attachments(attachments)
        except Exception as exc:
            log.error("Failed to download attachments: %s", exc)
            media_files = []

        # --- Async platforms (Instagram, TikTok) ---
        async def _run_async(name: str, fn, platform_key: str) -> None:
            try:
                formatted = format_for_platform(text, platform_key)
                result = await fn(formatted, media_files)
                post_id = result.get("id") or result.get("publish_id") or "n/a"
                results[name] = f"✅ Posted (id: `{post_id}`)"
            except Exception as exc:
                log.error("[%s] publish failed: %s", name, exc)
                results[name] = f"❌ {exc}"

        await asyncio.gather(
            *[_run_async(name, fn, key) for name, fn, key in ASYNC_PLATFORMS]
        )

        # --- Twitter (sync tweepy — run in thread pool executor) ---
        try:
            formatted = format_for_platform(text, "twitter")
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, post_to_twitter, formatted, media_files
            )
            results["Twitter"] = f"✅ Posted (id: `{result['id']}`)"
        except Exception as exc:
            log.error("[Twitter] publish failed: %s", exc)
            results["Twitter"] = f"❌ {exc}"

        return results


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(PublishCog(bot))
