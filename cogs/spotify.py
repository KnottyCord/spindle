"""EXPERIMENTAL Spotify Connect: makes the bot show up in a user's Spotify device list.

Off unless SPOTIFY_CONNECT=true. Needs Spotify Premium. Streaming your Spotify into a voice channel
for others is against Spotify's terms of use, so the account can be restricted. Use at your own risk.

How it works: /spotify connect starts go-librespot (https://github.com/devgianlu/go-librespot, GPL-3.0,
run as a separate program) logged in as that user. It writes raw audio to a named pipe, which is resampled
to 48 kHz and sent to Discord. The first time, the user pairs their account with a code at spotify.com/pair.
"""
import asyncio
import os
import queue
import shutil
import socket
import threading

import aiohttp
import discord
import numpy
import soxr
import function as func
from voicelink.utils import NOTICE_TTL

from discord import app_commands
from discord.ext import commands

ENABLED = os.getenv("SPOTIFY_CONNECT", "").lower() in ("1", "true", "yes")
DATA_DIR = os.getenv("SPOTIFY_DATA_DIR", "/data/spotify")
FRAME = 3840  # 20 ms of 48 kHz stereo 16-bit PCM, what discord.py expects
PAIR_TIMEOUT = 600  # seconds to wait for the user to approve the pairing


class LiveSource(discord.AudioSource):
    """Audio from go-librespot's pipe (44.1 kHz), resampled to Discord's 48 kHz. Returns silence instead of
    blocking while Spotify is paused, so discord.py's clock never stalls (a stall makes it rush afterwards)."""

    def __init__(self, fifo: str):
        self.fifo = fifo
        self.frames: queue.Queue[bytes] = queue.Queue(maxsize=10)  # ~200 ms; backpressure keeps it realtime
        self.running = True
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        while self.running:  # reopen whenever go-librespot closes the pipe
            resampler = soxr.ResampleStream(44100, 48000, 2, dtype="int16")
            raw, out = b"", b""
            with open(self.fifo, "rb", buffering=0) as pipe:
                while self.running and (chunk := pipe.read(3528)):
                    raw += chunk
                    whole = len(raw) // 4 * 4  # complete stereo samples only
                    samples = numpy.frombuffer(raw[:whole], numpy.int16).reshape(-1, 2)
                    raw = raw[whole:]
                    out += resampler.resample_chunk(samples).tobytes()
                    while len(out) >= FRAME:
                        frame, out = out[:FRAME], out[FRAME:]
                        try:
                            self.frames.put(frame, timeout=1)
                        except queue.Full:
                            pass

    def read(self) -> bytes:
        try:
            return self.frames.get_nowait()
        except queue.Empty:
            return b"\x00" * FRAME

    def cleanup(self):
        self.running = False
        try:  # wake the pump if it's still waiting for go-librespot to open the pipe
            os.close(os.open(self.fifo, os.O_WRONLY | os.O_NONBLOCK))
        except OSError:
            pass


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

class Session:
    def __init__(self, user: discord.abc.User, vc: discord.VoiceClient, device_name: str):
        self.user, self.vc, self.device_name = user, vc, device_name
        self.dir = os.path.join(DATA_DIR, str(user.id))
        self.fifo = f"/tmp/spindle-spotify-{vc.guild.id}.pcm"
        self.port = free_port()
        self.proc: asyncio.subprocess.Process | None = None

    async def start(self):
        os.makedirs(self.dir, exist_ok=True)
        with open(os.path.join(self.dir, "config.yml"), "w") as f:
            f.write(
                f"device_name: {self.device_name!r}\n"
                "device_type: speaker\n"
                "zeroconf_enabled: false\n"
                "credentials:\n  type: device_auth\n"
                "audio_backend: pipe\n"
                f"audio_output_pipe: {self.fifo}\n"
                "audio_output_pipe_format: s16le\n"
                "audio_output_pipe_wait_for_reader: true\n"
                "bitrate: 320\n"
                f"server:\n  enabled: true\n  address: localhost\n  port: {self.port}\n"
            )
        if os.path.exists(self.fifo):
            os.remove(self.fifo)
        os.mkfifo(self.fifo)
        self.proc = await asyncio.create_subprocess_exec(
            "go-librespot", "--config_dir", self.dir,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        asyncio.create_task(self._log())
        self.vc.play(LiveSource(self.fifo))

    async def _log(self):
        async for line in self.proc.stderr:
            text = line.decode(errors="replace").strip()
            if "level=info" not in text:
                func.logger.warning(f"go-librespot ({self.user}): {text}")

    async def api(self, path: str) -> dict | None:
        try:
            async with aiohttp.ClientSession() as s, s.get(f"http://127.0.0.1:{self.port}{path}", timeout=aiohttp.ClientTimeout(total=3)) as r:
                return await r.json() if r.status == 200 else None
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None

    async def stop(self):
        if self.vc.is_connected():
            self.vc.stop()
            await self.vc.disconnect(force=True)
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
            try:
                await asyncio.wait_for(self.proc.wait(), 5)
            except asyncio.TimeoutError:
                self.proc.kill()
        if os.path.exists(self.fifo):
            os.remove(self.fifo)

async def notice(interaction: discord.Interaction, text: str):
    """A private follow-up message that deletes itself like a notification."""
    message = await interaction.followup.send(text, ephemeral=True, wait=True)
    await message.delete(delay=NOTICE_TTL)

class Spotify(commands.Cog):
    group = app_commands.Group(name="spotify", description="Experimental: play your own Spotify through the bot (Premium)", guild_only=True)

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.sessions: dict[int, Session] = {}  # guild id -> session

    async def cog_unload(self):
        for s in list(self.sessions.values()):
            await s.stop()

    async def end(self, guild_id: int):
        if session := self.sessions.pop(guild_id, None):
            await session.stop()

    @group.command(name="connect", description="Show the bot as a device in your Spotify app")
    async def connect(self, interaction: discord.Interaction):
        voice = interaction.user.voice
        if not voice or not voice.channel:
            return await interaction.response.send_message("Join a voice channel first.", ephemeral=True, delete_after=NOTICE_TTL)
        if session := self.sessions.get(interaction.guild.id):
            return await interaction.response.send_message(
                f"Already streaming {session.user.mention}'s Spotify in {session.vc.channel.mention}. Use `/spotify disconnect` first.", ephemeral=True, delete_after=NOTICE_TTL)
        if player := interaction.guild.voice_client:  # the music player is here: offer to replace it
            if player.is_playing and not player.is_privileged(interaction.user, check_user_join=False):
                return await interaction.response.send_message(
                    "Music is playing here. Ask a DJ or wait until it ends, then try again.", ephemeral=True, delete_after=NOTICE_TTL)
            view = discord.ui.View(timeout=60)
            switch = discord.ui.Button(label="Stop music and switch to Spotify", style=discord.ButtonStyle.green)
            view.add_item(switch)

            async def on_switch(button_interaction: discord.Interaction):
                await button_interaction.response.edit_message(content="Switching to Spotify…", view=None, delete_after=NOTICE_TTL)  # answer within 3 s
                if button_interaction.guild.voice_client is player:
                    await player.teardown()
                await self.start_session(button_interaction, voice.channel)
            switch.callback = on_switch
            return await interaction.response.send_message(
                "Spindle is playing music here. Switch it to Spotify?", view=view, ephemeral=True, delete_after=NOTICE_TTL)

        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.start_session(interaction, voice.channel)

    async def start_session(self, interaction: discord.Interaction, channel: discord.VoiceChannel):
        device_name = f"{self.bot.user.name} ({interaction.guild.name})"[:60]
        vc = await channel.connect(self_deaf=True)
        session = Session(interaction.user, vc, device_name)
        self.sessions[interaction.guild.id] = session
        await session.start()

        pairing = None
        for _ in range(PAIR_TIMEOUT // 2):
            await asyncio.sleep(2)
            if session.proc.returncode is not None:
                await self.end(interaction.guild.id)
                return await notice(interaction,
                    "Spotify couldn't start. Are you already streaming in another server? Use `/spotify disconnect` there first.")
            if (await session.api("/") or {}).get("playback_ready"):
                if pairing:  # paired: the code is no longer needed
                    await pairing.delete(delay=0)  # delay: ignore it if already dismissed
                return await notice(interaction,
                    f"✅ **Ready!** Open Spotify, tap the **devices** icon and choose **{device_name}**.\n"
                    "Control everything from your Spotify app. Stop with `/spotify disconnect`.")
            if not pairing and (code := await session.api("/auth/code")):
                view = discord.ui.View().add_item(discord.ui.Button(label="Pair with Spotify", url=code["url"]))
                pairing = await interaction.followup.send(
                    f"**First time only:** link your Spotify account (Premium needed).\n"
                    f"Open the link, or go to **spotify.com/pair** and enter **`{code['code']}`**, then approve.\n"
                    "-# Streaming Spotify to others is against Spotify's terms; your account could be restricted.",
                    view=view, ephemeral=True)

        await self.end(interaction.guild.id)
        if pairing:
            await pairing.delete(delay=0)  # delay: ignore it if already dismissed
        await notice(interaction, "Pairing timed out. Run `/spotify connect` to try again.")

    @group.command(name="disconnect", description="Stop streaming Spotify and leave the voice channel")
    async def disconnect(self, interaction: discord.Interaction):
        if interaction.guild.id not in self.sessions:
            return await interaction.response.send_message("Spotify isn't connected here.", ephemeral=True, delete_after=NOTICE_TTL)
        await self.end(interaction.guild.id)
        await interaction.response.send_message("Spotify disconnected.", ephemeral=True, delete_after=NOTICE_TTL)

    @group.command(name="logout", description="Forget your linked Spotify account")
    async def logout(self, interaction: discord.Interaction):
        for guild_id, s in list(self.sessions.items()):
            if s.user.id == interaction.user.id:
                await self.end(guild_id)
        shutil.rmtree(os.path.join(DATA_DIR, str(interaction.user.id)), ignore_errors=True)
        await interaction.response.send_message("Your Spotify account is unlinked from this bot.", ephemeral=True, delete_after=NOTICE_TTL)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before, after):
        session = self.sessions.get(member.guild.id)
        if not session:
            return
        if not session.vc.is_connected() or not any(not m.bot for m in session.vc.channel.members):
            await self.end(member.guild.id)  # kicked, or everyone left

async def setup(bot: commands.Bot) -> None:
    if not ENABLED:
        return
    if not shutil.which("go-librespot"):
        func.logger.warning("SPOTIFY_CONNECT is on, but go-librespot isn't installed; /spotify is disabled.")
        return
    await bot.add_cog(Spotify(bot))
    func.logger.info("Spotify Connect (experimental) enabled.")
