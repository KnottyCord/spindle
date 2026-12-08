# Spindle: Self-Hosted Discord Music Bot (Docker + Lavalink)

[![CI](https://github.com/KnottyCord/spindle/actions/workflows/ci.yml/badge.svg)](https://github.com/KnottyCord/spindle/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Docker image](https://img.shields.io/badge/docker-ghcr.io%2Fknottycord%2Fspindle-2496ED?logo=docker&logoColor=white)](https://github.com/KnottyCord/spindle/pkgs/container/spindle)

**Spindle is a free, open-source Discord music bot that you host yourself with one `docker compose up`.**
It plays YouTube, YouTube Music, SoundCloud, Twitch, Bandcamp, Vimeo and direct audio links in voice channels.
It has slash commands, a button controller, saved playlists, lyrics, audio filters and 24/7 mode.

There is no public instance to invite: you run your own copy, on a home server, a VPS, a NAS or a Proxmox VM.

> Is your music bot breaking every time YouTube changes something? That is the main problem Spindle solves.
> The YouTube plugin is updated automatically every day, your bot installs updates by itself, and it messages you privately if music ever stops working.

**New to Docker or Linux?** Follow the step-by-step [beginner guide](GETTING_STARTED.md).

## Features

- **Music sources:** YouTube, YouTube Music, SoundCloud, Twitch streams, Bandcamp, Vimeo and HTTP links. Search by name or paste a URL.
- **Queue control:** play, play next, skip, back, seek, loop, shuffle, swap, move, history, autoplay.
- **Button controller:** an interactive player message you can customize, with an optional song-request channel.
- **Playlists:** saved per user, shareable with permissions, with import and export.
- **Lyrics:** looks up lyrics for the current song.
- **Audio effects:** nightcore, vaporwave, 8D, karaoke, speed, tremolo, vibrato, rotation, distortion, low-pass and channel mix.
- **Server settings:** DJ role, vote skip, default volume, duplicate track blocking, custom prefix, **24/7 mode** (stay in voice).
- **13 languages:** English, French, German, Spanish, Italian, Polish, Russian, Ukrainian, Japanese, Korean, Vietnamese, and Simplified and Traditional Chinese.
- **Slash commands and prefix commands** (default prefix `?`).
- **Spotify Connect (experimental, off by default):** let people pick the bot as a device in their own Spotify app. See [Spotify Connect](#spotify-connect-experimental).
- **Several voice channels at once:** add helper bots and Spindle plays in more than one voice channel of a server. See [Helper bots](#helper-bots).
- **Automatic updates:** a built-in updater installs new versions every 6 hours.
- **Welcome message:** when added to a server, it privately messages whoever added it with the setup commands (or posts them in the server if it can't).
- **Self-test alerts:** the bot sends its owner a private message when songs keep failing or its audio server is down, and again when it recovers.

## Why it keeps working

Most self-hosted music bots stop playing YouTube within weeks, because YouTube keeps changing how its player works. Spindle is built to keep up on its own:

- Playback goes through [Lavalink](https://github.com/lavalink-devs/Lavalink) with the [youtube-source](https://github.com/lavalink-devs/youtube-source) plugin. Every day, CI checks for a newer plugin build and publishes a new Lavalink image with it.
- A bundled [yt-cipher](https://github.com/kikkia/yt-cipher) service deciphers YouTube's signatures, as youtube-source recommends.
- [Renovate](https://docs.renovatebot.com/) keeps Lavalink, yt-cipher, MongoDB and Python dependencies current.
- The optional updater pulls those images every 6 hours, so running bots get fixes without anyone touching them.
- Every container restarts automatically, and the bot reconnects whenever Lavalink restarts.
- If playback still breaks, the bot tells its owner by private message instead of failing silently.

## Quick start

You need a 64-bit (x86) Linux machine with Docker. 2 CPU cores and 2 GB of RAM are enough for a few servers.
Never used Docker? The [beginner guide](GETTING_STARTED.md) walks through every step.

```sh
mkdir spindle && cd spindle
curl -fsSLO https://raw.githubusercontent.com/KnottyCord/spindle/main/docker-compose.yml
curl -fsSL https://raw.githubusercontent.com/KnottyCord/spindle/main/.env.example -o .env
nano .env              # fill in TOKEN, CLIENT_ID and YT_CIPHER_TOKEN
docker compose up -d
```

No git clone is needed: everything ships as images.

`YT_CIPHER_TOKEN` is any long random string, for example from `openssl rand -hex 24`.

Check that it started:
```sh
docker compose logs -f spindle   # look for "Logging As <your bot>"
```

### Create the Discord bot

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.
2. Copy the **Application ID** into `CLIENT_ID`.
3. On the **Bot** page, click **Reset Token** and copy the token into `TOKEN`.
4. On the same page, turn on **Message Content Intent**. Prefix commands need it, and the bot won't log in without it.
5. Invite the bot with this link, replacing `YOUR_APP_ID`:
   ```
   https://discord.com/oauth2/authorize?client_id=YOUR_APP_ID&scope=bot+applications.commands&permissions=281474980244672
   ```

The link asks for *View Audit Log* only so the bot can find who added it and send them the welcome message. You can untick it.

Join a voice channel and type `/play` followed by a song name or a link.

## Commands

| Category | Commands |
|---|---|
| Playback | `/play` `/search` `/playtop` `/forceplay` `/pause` `/resume` `/skip` `/back` `/seek` `/forward` `/rewind` `/replay` `/leave` |
| Queue | `/queue` `/nowplaying` `/history` `/loop` `/shuffle` `/swap` `/move` `/remove` `/clear` `/autoplay` |
| Playlists | `/playlist play` `create` `view` `add` `remove` `share` `export` `import` `rename` `delete` |
| Effects | `/nightcore` `/vaporwave` `/8d` `/karaoke` `/speed` `/tremolo` `/vibrato` `/rotation` `/distortion` `/lowpass` `/channelmix` `/cleareffect` |
| Settings | `/settings prefix` `language` `dj` `volume` `247` `setupchannel` `customcontroller` `duplicatetrack` `bypassvote` |
| Other | `/lyrics` `/help` `/ping` |

## Configuration

| File | What it controls |
|---|---|
| `.env` | Secrets: Discord token, application ID, cipher token, optional helper bot tokens (`HELPER_TOKENS`), optional lyrics tokens (`GENIUS_TOKEN`, `MUSIXMATCH_TOKEN`) |
| `settings.json` | Bot behaviour: prefix, embed colours, emojis, controller layout, queue and playlist limits, `health_alerts` |
| `lavalink/application.yml` | Audio sources and YouTube client settings (built into the Lavalink image) |

Keep secrets in `.env` only. `settings.json` holds no secrets.
Both config files are built into the images. To change one, download it next to `docker-compose.yml` and mount it
(`./settings.json:/app/settings.json:ro` on `spindle`, or `./application.yml:/opt/Lavalink/application.yml:ro` on `lavalink`).
The [beginner guide](GETTING_STARTED.md#changing-bot-settings) shows how.

### Helper bots

Discord lets one bot account be in only one voice channel per server. To play in two channels at once, Spindle needs a second bot account.
Helpers are extra accounts that run in the same container and use the same Lavalink and database. They have no commands of their own.
When someone uses `/play` in a voice channel while the main bot is busy in another channel of that server, a free helper joins them instead. The main bot answers the command and posts the controller.
After that, commands and buttons go to the bot in that person's voice channel.

1. Create another application in the [Developer Portal](https://discord.com/developers/applications) and copy its bot token (steps 1 to 3 above; it doesn't need Message Content Intent).
2. Invite it to the same server. It only needs to join and speak:
   ```
   https://discord.com/oauth2/authorize?client_id=HELPER_APP_ID&scope=bot&permissions=281474979857408
   ```
3. Add the token to `.env`, comma-separated for more than one helper, then run `docker compose up -d`:
   ```
   HELPER_TOKENS=helper-token-1,helper-token-2
   ```

The logs show a `Logging As` line for each helper. Known limits: helper players are not restored after a restart, and the dashboard (IPC) only sees the main bot.

### Spotify Connect (experimental)

> ⚠️ **Off by default, and use at your own risk.** Streaming your Spotify into a voice channel for other people is against
> Spotify's terms of use, so Spotify can restrict the account. It needs **Spotify Premium**, and it can break whenever Spotify changes things.

With it on, anyone can link their Spotify once and the bot stays in their Spotify app's device list:

1. Run `/spotify connect` once. It shows a short code: open the link, or enter the code at **spotify.com/pair**, and approve.
2. From then on: join a voice channel, tap the **devices** icon in Spotify and pick the bot. It joins your channel by itself
   and follows you if you move. Play, pause, skip and volume all work from the Spotify app.

`/spotify disconnect` stops it, and `/spotify logout` unlinks the account. If the music player is idle in your server it
makes way for Spotify; if music is playing, the bot DMs you a button to switch (a DJ can stop playing music).
Each person links their own account, so friends in a server can each use their own Spotify; nobody sees or controls
anyone else's. One Spotify stream per server at a time, on the main bot; different servers can stream at once. Music commands still work in other voice channels through helper bots.

To turn it on, set `SPOTIFY_CONNECT=true` in `.env` (or in your Docker manager's environment) and redeploy.
It uses [go-librespot](https://github.com/devgianlu/go-librespot) (GPL-3.0), which is bundled in the image as a separate program.

## Services

| Service | Role |
|---|---|
| `spindle` | the bot (`ghcr.io/knottycord/spindle`) |
| `lavalink` | audio server, with the youtube-source plugin |
| `yt-cipher` | YouTube signature deciphering |
| `mongo` | playlists and server settings |
| `updater` | optional: pulls new images every 6 hours (`COMPOSE_PROFILES=autoupdate` in `.env`) |

None of these services publish ports to your network. Everything talks over the internal Docker network, and only outbound connections are made.
The updater needs the Docker socket, which gives it full control of Docker on that machine. Remove `COMPOSE_PROFILES` from `.env` if you'd rather update by hand.

## Updating

With `COMPOSE_PROFILES=autoupdate` in `.env` (the default in `.env.example`), Spindle updates itself every 6 hours. To update right away:

```sh
docker compose pull && docker compose up -d
```

Using a Docker manager such as [Komodo](https://komo.do) or Portainer instead? Remove `COMPOSE_PROFILES` and turn on its own image auto-update.
In Komodo that means **Poll for Updates** *and* **Auto Update** in the stack's config (leave *Full Stack Auto Update* off); see [HOMELAB.md](HOMELAB.md).

## Troubleshooting

**YouTube songs won't play or fail to load.**
Run the update command above: a newer youtube-source build usually fixes it. Check `docker compose logs lavalink` for errors.
If every client fails, YouTube may be blocking your server's IP. As a last resort, youtube-source supports signing in with a **throwaway** Google account (see the comments in `lavalink/application.yml`). Never use your main account: it can get banned.

**The bot never messages me about problems.**
The owner of the Discord application gets the alerts. You must share a server with the bot and allow direct messages from that server's members.

**The bot doesn't log in, and the log mentions privileged intents.**
Turn on **Message Content Intent** on the Bot page of the Developer Portal.

**MongoDB keeps restarting on a Proxmox VM.**
MongoDB 5 and newer need the AVX CPU instructions. Set the VM's CPU type to `host`.

**Slash commands don't show up.**
Discord can take a few minutes to register them the first time. Make sure the invite link included the `applications.commands` scope.

## Running it on Proxmox

[HOMELAB.md](HOMELAB.md) is a full guide to running Spindle on a Proxmox VM, with Komodo redeploying it automatically whenever this repo changes.

## Credits and license

Spindle started from [Vocard](https://github.com/ChocoMeow/Vocard) by ChocoMeow. It is an independent project and is not affiliated with Vocard.
Released under the [MIT License](LICENSE).
