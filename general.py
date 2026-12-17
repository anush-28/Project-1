import discord
from discord.ext import commands


class General(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(description="Show all available commands.")
    async def help(self, ctx: commands.Context):
        embed = discord.Embed(title="Commands", color=discord.Color.blurple())
        embed.add_field(
            name="🎵 Music",
            value=(
                "`/join` — join your voice channel\n"
                "`/play <song name or URL>` — play or queue a song\n"
                "`/pause` / `/resume` — pause or resume\n"
                "`/skip` — skip the current song\n"
                "`/nowplaying` — show what's playing\n"
                "`/leave` — disconnect and clear the queue"
            ),
            inline=False,
        )
        embed.add_field(
            name="📺 Anime",
            value=(
                "`/anime <name>` — look up any anime\n"
                "`/notify channel #channel` — set the notification channel (admin)\n"
                "`/notify add <name>` — get pinged on new episodes (admin)\n"
                "`/notify remove <name>` — stop tracking (admin)\n"
                "`/notify list` — list tracked anime"
            ),
            inline=False,
        )
        embed.add_field(
            name="⚙️ Server",
            value="`/setwelcome #channel` — set the welcome message channel (admin)\n`/ping` — check bot latency",
            inline=False,
        )
        await ctx.reply(embed=embed)

    @commands.hybrid_command(description="Check the bot's latency.")
    async def ping(self, ctx: commands.Context):
        await ctx.reply(f"Pong! `{round(self.bot.latency * 1000)}ms`")

    @commands.command(description="(Owner only) Instantly sync slash commands to this server.")
    @commands.is_owner()
    async def syncguild(self, ctx: commands.Context):
        synced = await self.bot.tree.sync(guild=ctx.guild)
        await ctx.reply(f"Synced {len(synced)} commands to this server.")


async def setup(bot: commands.Bot):
    await bot.add_cog(General(bot))
