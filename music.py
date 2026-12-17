from __future__ import annotations

import asyncio

import discord
from discord.ext import commands
import yt_dlp as youtube_dl

youtube_dl.utils.bug_report_message = lambda: ""

YDL_OPTS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "nocheckcertificate": True,
    "ignoreerrors": False,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch",   # lets people type a song name instead of a URL
    "source_address": "0.0.0.0",
}

FFMPEG_OPTS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

ytdl = youtube_dl.YoutubeDL(YDL_OPTS)


class Track:
    __slots__ = ("title", "url", "webpage_url", "duration", "requester")

    def __init__(self, data: dict, requester: discord.abc.User):
        self.title = data.get("title", "Unknown title")
        self.url = data["url"]
        self.webpage_url = data.get("webpage_url", "")
        self.duration = data.get("duration", 0)
        self.requester = requester


class GuildMusicState:
    """Holds the queue + player loop for a single server."""

    def __init__(self, bot: commands.Bot, guild: discord.Guild):
        self.bot = bot
        self.guild = guild
        self.queue: asyncio.Queue[Track] = asyncio.Queue()
        self.next_event = asyncio.Event()
        self.current: Track | None = None
        self.voice: discord.VoiceClient | None = None
        self.player_task = bot.loop.create_task(self._player_loop())

    async def _player_loop(self):
        while True:
            self.next_event.clear()
            self.current = await self.queue.get()
            if self.voice is None or not self.voice.is_connected():
                continue
            source = discord.FFmpegPCMAudio(self.current.url, **FFMPEG_OPTS)
            source = discord.PCMVolumeTransformer(source, volume=0.5)
            self.voice.play(
                source,
                after=lambda e: self.bot.loop.call_soon_threadsafe(self.next_event.set),
            )
            await self.next_event.wait()

    def destroy(self):
        self.player_task.cancel()


class Music(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.states: dict[int, GuildMusicState] = {}

    def _state_for(self, guild: discord.Guild) -> GuildMusicState:
        if guild.id not in self.states:
            self.states[guild.id] = GuildMusicState(self.bot, guild)
        return self.states[guild.id]

    async def _ensure_voice(self, ctx: commands.Context) -> discord.VoiceClient | None:
        state = self._state_for(ctx.guild)
        if ctx.author.voice is None:
            await ctx.reply("Join a voice channel first.")
            return None
        if state.voice is None or not state.voice.is_connected():
            state.voice = await ctx.author.voice.channel.connect()
        elif state.voice.channel != ctx.author.voice.channel:
            await state.voice.move_to(ctx.author.voice.channel)
        return state.voice

    @commands.hybrid_command(description="Join your current voice channel.")
    async def join(self, ctx: commands.Context):
        voice = await self._ensure_voice(ctx)
        if voice:
            await ctx.reply(f"Joined **{voice.channel.name}**.")

    @commands.hybrid_command(description="Play a song by name or URL (YouTube/SoundCloud).")
    @discord.app_commands.describe(query="Song name or a direct URL")
    async def play(self, ctx: commands.Context, *, query: str):
        voice = await self._ensure_voice(ctx)
        if voice is None:
            return
        await ctx.defer()
        loop = asyncio.get_event_loop()
        try:
            data = await loop.run_in_executor(None, lambda: ytdl.extract_info(query, download=False))
        except Exception as exc:
            await ctx.reply(f"Couldn't find that: `{exc}`")
            return
        if "entries" in data:
            data = data["entries"][0]
        track = Track(data, ctx.author)
        state = self._state_for(ctx.guild)
        await state.queue.put(track)
        await ctx.reply(f"Queued **{track.title}**.")

    @commands.hybrid_command(description="Skip the current song.")
    async def skip(self, ctx: commands.Context):
        state = self._state_for(ctx.guild)
        if state.voice and (state.voice.is_playing() or state.voice.is_paused()):
            state.voice.stop()
            await ctx.reply("Skipped.")
        else:
            await ctx.reply("Nothing is playing.")

    @commands.hybrid_command(description="Pause playback.")
    async def pause(self, ctx: commands.Context):
        state = self._state_for(ctx.guild)
        if state.voice and state.voice.is_playing():
            state.voice.pause()
            await ctx.reply("Paused.")
        else:
            await ctx.reply("Nothing is playing.")

    @commands.hybrid_command(description="Resume playback.")
    async def resume(self, ctx: commands.Context):
        state = self._state_for(ctx.guild)
        if state.voice and state.voice.is_paused():
            state.voice.resume()
            await ctx.reply("Resumed.")
        else:
            await ctx.reply("Nothing is paused.")

    @commands.hybrid_command(description="Show the currently playing song.")
    async def nowplaying(self, ctx: commands.Context):
        state = self._state_for(ctx.guild)
        if state.current:
            await ctx.reply(f"Now playing **{state.current.title}** (requested by {state.current.requester.mention}).")
        else:
            await ctx.reply("Nothing is playing.")

    @commands.hybrid_command(description="Stop playback, clear the queue, and leave the voice channel.")
    async def leave(self, ctx: commands.Context):
        state = self.states.pop(ctx.guild.id, None)
        if state:
            state.destroy()
            if state.voice:
                await state.voice.disconnect()
        await ctx.reply("Disconnected.")


async def setup(bot: commands.Bot):
    await bot.add_cog(Music(bot))
