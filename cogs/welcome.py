"""Welcome message when Spindle is added to a server.

Sent privately to whoever added the bot (found in the audit log, if the bot may read it).
Otherwise it is posted in the server's system channel, or the first text channel the bot can write in.
"""
import discord
import function as func

from discord.ext import commands

WELCOME = (
    "👋 **Thanks for adding {bot} to {guild}!**\n"
    "It works right away: join a voice channel and type `/play` with a song name or a link.\n\n"
    "**Optional setup** (needs *Manage Server*):\n"
    "• `/settings setupchannel`: create a song-request channel with a live player\n"
    "• `/settings language`: change the bot's language\n"
    "• `/settings dj`: choose a DJ role that controls the queue\n"
    "• `/settings 247`: keep the bot in voice when nobody is listening\n\n"
    "All commands: `/help` · Guide: https://github.com/KnottyCord/spindle"
)

class Welcome(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def find_inviter(self, guild: discord.Guild) -> discord.Member | discord.User | None:
        if not guild.me.guild_permissions.view_audit_log:
            return None
        try:
            async for entry in guild.audit_logs(action=discord.AuditLogAction.bot_add, limit=5):
                if entry.target and entry.target.id == self.bot.user.id:
                    return entry.user
        except discord.HTTPException:
            pass
        return None

    def find_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        channels = [guild.system_channel] + guild.text_channels
        return next((c for c in channels if c and c.permissions_for(guild.me).send_messages), None)

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        text = WELCOME.format(bot=self.bot.user.name, guild=guild.name)

        inviter = await self.find_inviter(guild)
        if inviter:
            try:
                return await inviter.send(text)
            except discord.HTTPException:
                pass  # DMs closed; fall back to the server

        channel = self.find_channel(guild)
        if channel:
            mention = f"{inviter.mention} " if inviter else ""
            try:
                await channel.send(mention + text)
            except discord.HTTPException as e:
                func.logger.warning(f"Could not send the welcome message in {guild.name}: {e}")

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Welcome(bot))
