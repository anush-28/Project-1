import asyncio
import logging
import os

import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("COMMAND_PREFIX", "!")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")

intents = discord.Intents.default()
intents.message_content = True   # needed so prefix commands (e.g. "!play") work
intents.members = True           # needed for welcome messages
intents.voice_states = True      # needed for music / voice channels

EXTENSIONS = ("cogs.music", "cogs.anime", "cogs.welcome", "cogs.general")


class AnimeMusicBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=PREFIX, intents=intents, help_command=None)

    async def setup_hook(self):
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            log.info("Loaded extension %s", ext)
        # Global slash command sync can take up to ~1 hour to show up everywhere.
        # Use the owner-only "!syncguild" command (in cogs/general.py) for an
        # instant sync in one server while you're testing.
        synced = await self.tree.sync()
        log.info("Synced %d global slash commands", len(synced))

    async def on_ready(self):
        log.info("Logged in as %s (ID: %s)", self.user, self.user.id)
        await self.change_presence(activity=discord.Game(name=f"{PREFIX}help | /help"))


bot = AnimeMusicBot()

if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set. Copy .env.example to .env and fill it in.")
    asyncio.run(bot.start(TOKEN))
