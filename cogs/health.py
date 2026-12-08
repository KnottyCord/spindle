"""Self-test: private-messages the bot owner when music stops working, and again when it recovers.

Signals, in order of how often they catch real outages:
  1. Songs failing to play (YouTube changes usually show up here first).
  2. No Lavalink node reachable for a few minutes.
  3. A YouTube search test every 30 minutes.
Only state changes are sent, so the owner gets one "broken" and one "fixed" message per outage.
"""
import time
from collections import deque

import discord
import voicelink
import function as func

from discord.ext import commands, tasks
from voicelink.config import Config

PLAYBACK_FAILS = 2          # failed songs within PLAYBACK_WINDOW that count as an outage
PLAYBACK_WINDOW = 600       # seconds
NODE_DOWN_CHECKS = 2        # consecutive 3-minute checks without a node
SEARCH_EVERY = 10           # run the search test every Nth check (30 minutes)
HELP_URL = "https://github.com/KnottyCord/spindle#troubleshooting"

class Health(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.failures: deque[float] = deque()
        self.problem: tuple[str, str] | None = None  # (kind, description)
        self.node_down = 0
        self.runs = 0
        if Config().health_alerts:
            self.check.start()

    def cog_unload(self):
        self.check.cancel()

    async def notify(self, text: str) -> None:
        try:
            info = await self.bot.application_info()
            owner = info.team.owner if info.team else info.owner
            await owner.send(text)
        except (discord.HTTPException, AttributeError) as e:
            func.logger.warning(f"Health alert could not be sent to the bot owner: {e}")

    async def report(self, kind: str, description: str) -> None:
        if self.problem:
            return
        self.problem = (kind, description)
        func.logger.warning(f"Health check failed: {description}")
        await self.notify(
            f"⚠️ **{self.bot.user.name} has a problem.**\n{description}\n\n"
            f"Updating usually fixes it: `docker compose pull && docker compose up -d`\n"
            f"More help: {HELP_URL}"
        )

    async def resolve(self, *kinds: str) -> None:
        if not self.problem or self.problem[0] not in kinds:
            return
        func.logger.info("Health check recovered.")
        self.problem = None
        self.failures.clear()
        await self.notify(f"✅ **{self.bot.user.name} is working again.**")

    @commands.Cog.listener()
    async def on_voicelink_track_exception(self, player, track, error: dict):
        if not Config().health_alerts:
            return
        now = time.monotonic()
        self.failures.append(now)
        while self.failures and now - self.failures[0] > PLAYBACK_WINDOW:
            self.failures.popleft()
        if len(self.failures) >= PLAYBACK_FAILS:
            await self.report(
                "playback",
                f"{len(self.failures)} songs failed to play in the last {PLAYBACK_WINDOW // 60} minutes.\n"
                f"Last error: `{error.get('message') or 'unknown'}`"
            )

    @commands.Cog.listener()
    async def on_voicelink_track_start(self, player, track, *_):
        # A song is playing, so the node and playback both work.
        await self.resolve("playback", "node", "search")

    @tasks.loop(minutes=3)
    async def check(self):
        await self.bot.wait_until_ready()
        nodes = [n for n in voicelink.NodePool._nodes.values() if n._available]

        if not nodes:
            self.node_down += 1
            if self.node_down >= NODE_DOWN_CHECKS:
                await self.report("node", "The bot can't reach its audio server (Lavalink) for several minutes.")
            return
        self.node_down = 0
        await self.resolve("node")

        self.runs += 1
        if self.runs % SEARCH_EVERY != 1:
            return
        try:
            tracks = await nodes[0].get_tracks("ytsearch:lofi hip hop", requester=self.bot.user)
            if not tracks:
                raise voicelink.TrackLoadError("no results")
        except Exception as e:
            await self.report("search", f"A YouTube search test failed: `{e}`")
        else:
            await self.resolve("search")

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Health(bot))
