"""EXPERIMENTAL Spotify Connect: makes the bot show up in a user's Spotify device list.

Off unless SPOTIFY_CONNECT=true. Needs Spotify Premium. Streaming your Spotify into a voice channel
for others is against Spotify's terms of use, so the account can be restricted. Use at your own risk.

How it works: /spotify connect links a user's account once (a code at spotify.com/pair). From then on the bot
keeps one go-librespot (https://github.com/devgianlu/go-librespot, GPL-3.0, run as a separate program) running
per linked user, so the bot is always in their Spotify device list. Picking it there makes the bot join the
user's voice channel; go-librespot writes raw audio to a named pipe, which is resampled to 48 kHz for Discord.
"""
import asyncio
import json
import os
import queue
import shutil
import socket
import threading
import time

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

class Device:
    """One linked Spotify account. go-librespot runs for as long as the bot does, so the bot stays in
    that user's Spotify device list; picking it there makes the bot join the user's voice channel."""

    def __init__(self, bot: commands.Bot, user_id: int, on_event):
        self.bot, self.user_id, self.on_event = bot, user_id, on_event
        self.dir = os.path.join(DATA_DIR, str(user_id))
        self.fifo = f"/tmp/spindle-spotify-{user_id}.pcm"
        self.port = free_port()
        self.proc: asyncio.subprocess.Process | None = None
        self.vc: discord.VoiceClient | None = None
        self.active = False  # picked in the user's Spotify app
        self.told_busy = False  # already DMed that the bot can't join
        self.refused: list[float] = []  # when Spotify last refused to unlock a song
        self.told_refused_at = 0.0
        self.lock = asyncio.Lock()
        self.running = True
        self.task = asyncio.create_task(self._run())
        self.task.add_done_callback(
            lambda t: t.cancelled() or not t.exception() or func.logger.error(f"Spotify device for user {user_id} crashed", exc_info=t.exception()))

    @staticmethod
    def is_linked(user_dir: str) -> bool:
        try:
            with open(os.path.join(user_dir, "state.json")) as f:
                return bool((json.load(f).get("credentials") or {}).get("data"))  # set once pairing is done
        except (OSError, ValueError):
            return False

    async def _run(self):
        os.makedirs(self.dir, exist_ok=True)
        while self.running:  # restart go-librespot if it ever stops
            with open(os.path.join(self.dir, "config.yml"), "w") as f:
                f.write(
                    f"device_name: {self.bot.user.name!r}\n"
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
            if not os.path.exists(self.fifo):
                os.mkfifo(self.fifo)
            self.proc = await asyncio.create_subprocess_exec(
                "go-librespot", "--config_dir", self.dir,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
            )
            watchers = [asyncio.create_task(self._log()), asyncio.create_task(self._events())]
            await self.proc.wait()
            for w in watchers:
                w.cancel()
            if self.running:
                func.logger.warning(f"go-librespot for user {self.user_id} stopped (code {self.proc.returncode}); restarting in 10 s.")
                await asyncio.sleep(10)

    async def _log(self):
        async for line in self.proc.stderr:
            text = line.decode(errors="replace").strip()
            if "level=info" not in text:
                func.logger.warning(f"go-librespot ({self.user_id}): {text}")
            if "Spotify refused the audio key" in text:
                # Spotify no longer unlocks songs for this kind of device on most accounts
                # (devgianlu/go-librespot#279), and go-librespot would skip through the whole playlist.
                now = time.monotonic()
                self.refused = [t for t in self.refused if now - t < 10] + [now]
                if len(self.refused) >= 3:
                    self.refused.clear()
                    await self.on_event(self, "refused")

    async def _events(self):
        async with aiohttp.ClientSession() as s:
            while True:  # the server needs a moment to start
                try:
                    async with s.ws_connect(f"http://127.0.0.1:{self.port}/events") as ws:
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                try:
                                    await self.on_event(self, msg.json().get("type"))
                                except Exception as e:
                                    func.logger.error("Spotify event failed", exc_info=e)
                except aiohttp.ClientError:
                    pass
                await asyncio.sleep(1)

    async def api(self, path: str, method: str = "GET") -> dict | None:
        try:
            async with aiohttp.ClientSession() as s, s.request(method, f"http://127.0.0.1:{self.port}{path}", timeout=aiohttp.ClientTimeout(total=3)) as r:
                return await r.json(content_type=None) if r.status == 200 else None  # None for an empty reply too
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            return None

    async def stop(self):
        self.running = False
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
            try:
                await asyncio.wait_for(self.proc.wait(), 5)
            except asyncio.TimeoutError:
                self.proc.kill()
        self.task.cancel()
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
        self.devices: dict[int, Device] = {}  # user id -> device

    async def cog_load(self):
        if os.path.isdir(DATA_DIR):
            for name in os.listdir(DATA_DIR):
                if name.isdigit() and Device.is_linked(os.path.join(DATA_DIR, name)):
                    self.devices[int(name)] = Device(self.bot, int(name), self.on_spotify_event)

    async def cog_unload(self):
        for device in list(self.devices.values()):
            await self.leave(device)
            await device.stop()

    # ---- following the user ----

    async def on_spotify_event(self, device: Device, kind: str):
        if kind in ("active", "playing"):
            device.active = True
            await self.join(device)
        elif kind == "inactive":
            device.active = device.told_busy = False
            await self.leave(device)
        elif kind == "refused":
            device.active = False
            await self.leave(device, pause=True)
            if time.monotonic() - device.told_refused_at > 3600:  # at most one DM an hour
                device.told_refused_at = time.monotonic()
                await self.tell_refused(device)

    async def tell_refused(self, device: Device):
        try:
            user = self.bot.get_user(device.user_id) or await self.bot.fetch_user(device.user_id)
            await user.send(
                "Spotify won't let Spindle play your songs: it refused to unlock them, so I paused your Spotify "
                "instead of skipping through your whole playlist.\n"
                "This is Spotify's choice, not a bug: Spotify is phasing out speakers like Spindle and only lets "
                "accounts that recently used one keep playing on them. Nothing can be changed on our side.\n"
                "Spotify links still work with `/play`: the bot finds the songs on YouTube instead.")
        except discord.HTTPException:
            pass

    async def join(self, device: Device, replace_music: bool = False):
        """Join the voice channel the user is in, if any. Otherwise wait for them to join one."""
        await self.bot.wait_until_ready()
        async with device.lock:
            if device.vc and device.vc.is_connected():
                return
            member = next((m for g in self.bot.guilds if (m := g.get_member(device.user_id)) and m.voice and m.voice.channel), None)
            if not member:
                return  # on_voice_state_update joins when they do
            if busy := member.guild.voice_client:
                if isinstance(busy, discord.VoiceClient):  # someone else's Spotify
                    return await self.tell_busy(device, member, "someone else's Spotify is playing there")
                if busy.is_playing and not replace_music:
                    return await self.tell_busy(device, member, "music is playing there", offer_switch=True)
                await busy.teardown()  # idle (or the user chose to switch): replace the music player
            device.vc = await member.voice.channel.connect(self_deaf=True)
            device.vc.play(LiveSource(device.fifo))
            device.told_busy = False

    async def tell_busy(self, device: Device, member: discord.Member, why: str, offer_switch: bool = False):
        """DM the user once (not on every song) that the bot can't join, with a switch button for music."""
        if device.told_busy:
            return
        device.told_busy = True
        view = None
        if offer_switch:
            view = discord.ui.View(timeout=600)
            switch = discord.ui.Button(label="Stop the music and play my Spotify", style=discord.ButtonStyle.green)
            view.add_item(switch)

            async def on_switch(interaction: discord.Interaction):
                player = member.guild.voice_client
                if player and not isinstance(player, discord.VoiceClient) and player.is_playing \
                        and not player.is_privileged(member, check_user_join=False):
                    return await interaction.response.send_message(
                        "Only a DJ can stop music that's playing. Ask one, or wait until it ends.", delete_after=NOTICE_TTL)
                await interaction.response.edit_message(content="Switching to your Spotify…", view=None, delete_after=NOTICE_TTL)
                device.told_busy = False
                await self.join(device, replace_music=True)
            switch.callback = on_switch
        try:
            await member.send(f"Spindle can't join you in **{member.guild.name}** right now: {why}.", view=view)
        except discord.HTTPException:
            pass

    async def leave(self, device: Device, pause: bool = False):
        async with device.lock:
            if pause:
                await device.api("/player/pause", "POST")
            if vc := device.vc:
                device.vc = None
                vc.stop()
                await vc.disconnect(force=True)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.id == self.bot.user.id and after.channel is None:  # the bot was disconnected or kicked
            for device in self.devices.values():
                if device.vc and device.vc.guild == member.guild:
                    await self.leave(device, pause=True)
            return
        device = self.devices.get(member.id)
        if not device or before.channel == after.channel:
            return
        if device.vc and after.channel and after.channel.guild == device.vc.guild:
            return await device.vc.move_to(after.channel)  # the bot follows its owner
        if device.vc:
            await self.leave(device, pause=after.channel is None)
        if after.channel and device.active:
            await self.join(device)

    # ---- commands ----

    @group.command(name="connect", description="Link your Spotify so the bot shows up as a device in your Spotify app")
    async def connect(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        if (device := self.devices.get(user_id)) and Device.is_linked(device.dir):
            return await interaction.response.send_message(
                f"✅ You're all set. Join a voice channel, open Spotify, tap the **devices** icon and pick **{self.bot.user.name}**. "
                "The bot joins you by itself.", ephemeral=True, delete_after=NOTICE_TTL)

        await interaction.response.defer(ephemeral=True, thinking=True)
        if not device:
            device = self.devices[user_id] = Device(self.bot, user_id, self.on_spotify_event)
        pairing = None
        for _ in range(PAIR_TIMEOUT // 2):
            await asyncio.sleep(2)
            if (await device.api("/") or {}).get("playback_ready"):
                if pairing:  # paired: the code is no longer needed
                    await pairing.delete(delay=0)  # delay: ignore it if already dismissed
                return await notice(interaction,
                    f"✅ **Linked!** From now on, **{self.bot.user.name}** is in your Spotify device list. Join a voice channel, "
                    "pick it in Spotify, and the bot joins you. `/spotify disconnect` stops it, `/spotify logout` unlinks.")
            if not pairing and (code := await device.api("/auth/code")):
                view = discord.ui.View().add_item(discord.ui.Button(label="Pair with Spotify", url=code["url"]))
                pairing = await interaction.followup.send(
                    f"**One time only:** link your Spotify account (Premium needed).\n"
                    f"Open the link, or go to **spotify.com/pair** and enter **`{code['code']}`**, then approve.\n"
                    "-# Streaming Spotify to others is against Spotify's terms; your account could be restricted.",
                    view=view, ephemeral=True, wait=True)

        if self.devices.get(user_id) is device:
            del self.devices[user_id]
        await device.stop()
        shutil.rmtree(device.dir, ignore_errors=True)
        if pairing:
            await pairing.delete(delay=0)
        await notice(interaction, "Pairing timed out. Run `/spotify connect` to try again.")

    @group.command(name="disconnect", description="Stop playing your Spotify here (you stay linked)")
    async def disconnect(self, interaction: discord.Interaction):
        here = [d for d in self.devices.values() if d.vc and d.vc.guild == interaction.guild]
        if not here:
            return await interaction.response.send_message("Spotify isn't playing here.", ephemeral=True, delete_after=NOTICE_TTL)
        await interaction.response.defer(ephemeral=True)
        for device in here:
            await self.leave(device, pause=True)
        await notice(interaction, "Spotify stopped. Pick the bot in Spotify again whenever you like.")

    @group.command(name="logout", description="Unlink your Spotify account from the bot")
    async def logout(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        if device := self.devices.pop(interaction.user.id, None):
            await self.leave(device)
            await device.stop()
        shutil.rmtree(os.path.join(DATA_DIR, str(interaction.user.id)), ignore_errors=True)
        await notice(interaction, "Your Spotify account is unlinked from this bot.")


async def setup(bot: commands.Bot) -> None:
    if not ENABLED:
        return
    if not shutil.which("go-librespot"):
        func.logger.warning("SPOTIFY_CONNECT is on, but go-librespot isn't installed; /spotify is disabled.")
        return
    await bot.add_cog(Spotify(bot))
    func.logger.info("Spotify Connect (experimental) enabled.")
