from __future__ import annotations

import datetime as dt
import json
import os

import aiohttp
import discord
from discord.ext import commands, tasks

ANILIST_URL = "https://graphql.anilist.co"
TRACK_PATH = "data/anime_tracking.json"

SEARCH_QUERY = """
query ($search: String) {
  Media(search: $search, type: ANIME) {
    id
    title { romaji english }
    description(asHtml: false)
    episodes
    status
    averageScore
    genres
    siteUrl
    coverImage { large }
    nextAiringEpisode { episode airingAt timeUntilAiring }
  }
}
"""

NEXT_EP_QUERY = """
query ($id: Int) {
  Media(id: $id, type: ANIME) {
    id
    title { romaji }
    nextAiringEpisode { episode airingAt timeUntilAiring }
  }
}
"""


def _load() -> dict:
    if not os.path.exists(TRACK_PATH):
        return {}
    with open(TRACK_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict):
    os.makedirs(os.path.dirname(TRACK_PATH), exist_ok=True)
    with open(TRACK_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class Anime(commands.Cog):
    """
    /anime <name>            - look up any anime
    /notify channel #chan    - set the notification channel (admin)
    /notify add <name>       - track an anime for new-episode pings (admin)
    /notify remove <name>    - stop tracking (admin)
    /notify list             - list tracked anime
    """

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.tracking = _load()  # {guild_id: {"channel_id": int, "anime": {anilist_id: {"title":, "last_notified_ep":}}}}
        self.session: aiohttp.ClientSession | None = None
        self.check_airing.start()

    def cog_unload(self):
        self.check_airing.cancel()
        if self.session:
            self.bot.loop.create_task(self.session.close())

    async def _query(self, query: str, variables: dict) -> dict | None:
        if self.session is None:
            self.session = aiohttp.ClientSession()
        async with self.session.post(ANILIST_URL, json={"query": query, "variables": variables}) as resp:
            payload = await resp.json()
            return (payload.get("data") or {}).get("Media")

    @commands.hybrid_command(description="Look up any anime.")
    @discord.app_commands.describe(name="Anime title to search for")
    async def anime(self, ctx: commands.Context, *, name: str):
        await ctx.defer()
        media = await self._query(SEARCH_QUERY, {"search": name})
        if not media:
            await ctx.reply(f"Couldn't find an anime called **{name}**.")
            return

        title = media["title"]["english"] or media["title"]["romaji"]
        desc = (media.get("description") or "No description available.").replace("<br>", "\n").replace("<i>", "").replace("</i>", "")
        if len(desc) > 500:
            desc = desc[:500] + "…"

        embed = discord.Embed(title=title, url=media["siteUrl"], description=desc, color=discord.Color.orange())
        embed.set_thumbnail(url=media["coverImage"]["large"])
        embed.add_field(name="Status", value=media.get("status", "Unknown"))
        embed.add_field(name="Episodes", value=media.get("episodes") or "Ongoing")
        embed.add_field(name="Score", value=media.get("averageScore") or "N/A")
        if media.get("genres"):
            embed.add_field(name="Genres", value=", ".join(media["genres"]), inline=False)

        nxt = media.get("nextAiringEpisode")
        if nxt:
            when = dt.datetime.fromtimestamp(nxt["airingAt"], tz=dt.timezone.utc)
            embed.add_field(
                name="Next episode",
                value=f"Episode {nxt['episode']} airs <t:{int(when.timestamp())}:R>",
                inline=False,
            )
        await ctx.reply(embed=embed)

    @commands.hybrid_group(name="notify", description="Manage anime episode notifications for this server.")
    @commands.has_permissions(manage_guild=True)
    async def notify(self, ctx: commands.Context):
        if ctx.invoked_subcommand is None:
            await ctx.reply("Use `/notify add`, `/notify remove`, `/notify list` or `/notify channel`.")

    @notify.command(name="channel", description="Set the channel used for episode notifications.")
    async def notify_channel(self, ctx: commands.Context, channel: discord.TextChannel):
        cfg = self.tracking.setdefault(str(ctx.guild.id), {"channel_id": None, "anime": {}})
        cfg["channel_id"] = channel.id
        _save(self.tracking)
        await ctx.reply(f"Notifications will be posted in {channel.mention}.")

    @notify.command(name="add", description="Get notified when a new episode of this anime airs.")
    async def notify_add(self, ctx: commands.Context, *, name: str):
        media = await self._query(SEARCH_QUERY, {"search": name})
        if not media:
            await ctx.reply(f"Couldn't find an anime called **{name}**.")
            return
        cfg = self.tracking.setdefault(str(ctx.guild.id), {"channel_id": ctx.channel.id, "anime": {}})
        title = media["title"]["english"] or media["title"]["romaji"]
        nxt = media.get("nextAiringEpisode")
        # baseline so we don't immediately re-announce an episode that already aired
        last_known_aired = (nxt["episode"] - 1) if nxt else (media.get("episodes") or 0)
        cfg["anime"][str(media["id"])] = {"title": title, "last_notified_ep": last_known_aired}
        _save(self.tracking)
        await ctx.reply(f"Now tracking **{title}** — I'll post here (or your configured channel) when a new episode airs.")

    @notify.command(name="remove", description="Stop tracking an anime.")
    async def notify_remove(self, ctx: commands.Context, *, name: str):
        cfg = self.tracking.get(str(ctx.guild.id), {"anime": {}})
        removed = None
        for anilist_id, info in list(cfg.get("anime", {}).items()):
            if info["title"].lower() == name.lower():
                removed = info["title"]
                del cfg["anime"][anilist_id]
        _save(self.tracking)
        await ctx.reply(f"Stopped tracking **{removed}**." if removed else "That anime wasn't being tracked.")

    @notify.command(name="list", description="List anime currently tracked in this server.")
    async def notify_list(self, ctx: commands.Context):
        cfg = self.tracking.get(str(ctx.guild.id), {"anime": {}})
        if not cfg.get("anime"):
            await ctx.reply("No anime are being tracked yet.")
            return
        titles = "\n".join(f"• {info['title']}" for info in cfg["anime"].values())
        await ctx.reply(f"**Tracked anime:**\n{titles}")

    @tasks.loop(minutes=15)
    async def check_airing(self):
        changed = False
        for guild_id, cfg in self.tracking.items():
            channel_id = cfg.get("channel_id")
            channel = self.bot.get_channel(channel_id) if channel_id else None
            if channel is None:
                continue
            for anilist_id, info in cfg.get("anime", {}).items():
                media = await self._query(NEXT_EP_QUERY, {"id": int(anilist_id)})
                if not media:
                    continue
                nxt = media.get("nextAiringEpisode")
                if not nxt:
                    continue  # series has finished airing, or isn't scheduled yet
                last_aired = nxt["episode"] - 1
                if last_aired > info.get("last_notified_ep", 0):
                    await channel.send(f"📺 **{info['title']}** episode {last_aired} just aired!")
                    info["last_notified_ep"] = last_aired
                    changed = True
        if changed:
            _save(self.tracking)

    @check_airing.before_loop
    async def before_check_airing(self):
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot):
    await bot.add_cog(Anime(bot))
