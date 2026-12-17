import json
import os

import discord
from discord.ext import commands

CONFIG_PATH = "data/guild_config.json"


def _load() -> dict:
    if not os.path.exists(CONFIG_PATH):
        return {}
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class Welcome(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.config = _load()

    def _guild_cfg(self, guild_id: int) -> dict:
        return self.config.setdefault(str(guild_id), {})

    @commands.hybrid_command(name="setwelcome", description="Set the channel used for welcome messages.")
    @commands.has_permissions(manage_guild=True)
    @discord.app_commands.describe(channel="Channel to post welcome messages in")
    async def setwelcome(self, ctx: commands.Context, channel: discord.TextChannel):
        cfg = self._guild_cfg(ctx.guild.id)
        cfg["welcome_channel_id"] = channel.id
        _save(self.config)
        await ctx.reply(f"Welcome messages will now be sent in {channel.mention}.")

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        cfg = self.config.get(str(member.guild.id), {})
        channel_id = cfg.get("welcome_channel_id")
        channel = member.guild.get_channel(channel_id) if channel_id else member.guild.system_channel
        if channel is None:
            return
        embed = discord.Embed(
            title="Welcome!",
            description=f"Hey {member.mention}, welcome to **{member.guild.name}**! 🎉",
            color=discord.Color.blurple(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Member #{member.guild.member_count}")
        await channel.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome(bot))
