# sf3Bot — Discord → Social Media Publisher

A Discord bot that turns a channel into a cross-posting dashboard. Write a draft, attach your media, and trigger a publish — the bot posts to **Instagram**, **TikTok**, and **Twitter/X** simultaneously.

---

## How It Works

```
Discord channel (draft message + image/video attachments)
        ↓
Bot reads content via /publish or 🚀 reaction
        ↓
Adapter layer formats text + uploads media per platform
        ↓
Posts to: Instagram · TikTok · Twitter/X
        ↓
Bot replies in Discord with a results embed (✅/❌ per platform)
```

---

## Prerequisites

| Tool | Version |
|---|---|
| Python | 3.11+ |
| pip | Latest |

You also need **approved API access** for each platform you want to post to — see the checklist below.

---

## Setup

### 1. Clone and install

```bash
git clone https://github.com/keanlouis30/sf3Bot.git
cd sf3Bot

python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your credentials:

```env
# Discord (required)
DISCORD_TOKEN=your_bot_token_here

# Instagram — Meta Graph API
IG_USER_ID=your_ig_user_id
IG_ACCESS_TOKEN=your_long_lived_access_token

# TikTok — Content Posting API
TIKTOK_ACCESS_TOKEN=your_tiktok_access_token
TIKTOK_CLIENT_KEY=your_tiktok_client_key

# Twitter / X
TWITTER_API_KEY=your_api_key
TWITTER_API_SECRET=your_api_secret
TWITTER_ACCESS_TOKEN=your_access_token
TWITTER_ACCESS_SECRET=your_access_secret

# Cloudinary (required for Instagram — free tier works)
CLOUDINARY_URL=cloudinary://api_key:api_secret@cloud_name
```

### 3. Discord bot configuration

In the [Discord Developer Portal](https://discord.com/developers/applications):
- Enable **Message Content Intent** and **Server Members Intent** under *Bot → Privileged Gateway Intents*
- Invite the bot to your server with the `bot` and `applications.commands` OAuth2 scopes

### 4. Run the bot

```bash
python -m bot.main
```

You should see: `✅ Logged in as YourBot#1234 — slash commands synced`

---

## Usage

### `/publish` slash command

Run `/publish` in the channel where your draft lives. The bot reads the most recent non-bot message (text + attachments) and posts to all platforms.

### 🚀 Reaction trigger

React to **any specific message** with 🚀 to publish that message. Useful when you want to pick an older draft rather than the most recent one.

---

## Platform API Checklist

| Platform | What you need | Approval time |
|---|---|---|
| **Discord** | Bot token from Developer Portal | Immediate |
| **Instagram** | Meta for Developers app + `instagram_content_publish` permission | 1–5 days |
| **TikTok** | TikTok Developer app + Content Posting API (`video.publish` scope) | 3–7 days |
| **Twitter/X** | Developer Portal app + Basic tier or Free (limited) | Immediate |
| **Cloudinary** | Free account at cloudinary.com | Immediate |

> The bot starts and responds even if API keys are missing — it will report per-platform failures in the results embed rather than crashing.

---

## Project Structure

```
sf3Bot/
├── bot/
│   ├── main.py                  # Entry point
│   └── commands/
│       └── publish.py           # /publish command + 🚀 reaction listener
├── platforms/
│   ├── instagram.py             # Meta Graph API adapter
│   ├── tiktok.py                # TikTok Content Posting API adapter
│   └── twitter.py               # Twitter API v2 adapter
├── utils/
│   ├── media.py                 # Discord attachment downloader
│   └── formatter.py             # Per-platform text trimming
├── .env.example                 # Environment variable template
├── requirements.txt
└── README.md
```

---

## Extending the Bot

- **Platform toggle** — Pass a `platforms` option to `/publish` to target specific platforms
- **Scheduling** — Add `APScheduler` to queue posts at a specific time
- **Draft preview** — Send a formatted embed and wait for a ✅ button before publishing
- **Threads** — Parse multi-message Discord threads as a carousel (Instagram) or thread (Twitter)
- **LinkedIn** — Same upload-then-publish pattern as Instagram via the LinkedIn Marketing API
- **Meta Threads** — Same Graph API, swap `/media` for `/threads`
