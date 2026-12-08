# Spindle: Self-Hosted Discord Music Bot (Docker + Lavalink)

[![CI](https://github.com/KnottyCord/spindle/actions/workflows/ci.yml/badge.svg)](https://github.com/KnottyCord/spindle/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Docker image](https://img.shields.io/badge/docker-ghcr.io%2Fknottycord%2Fspindle-2496ED?logo=docker&logoColor=white)](https://github.com/KnottyCord/spindle/pkgs/container/spindle)

**Spindle is a free, open-source Discord music bot that you host yourself with one `docker compose up`.**
It plays YouTube, YouTube Music, SoundCloud, Twitch, Bandcamp, Vimeo and direct audio links in voice channels.
It has slash commands, a button controller, saved playlists, lyrics, audio filters and 24/7 mode.

There is no public instance to invite: you run your own copy, on a home server, a VPS, a NAS or a Proxmox VM.

> Is your music bot breaking every time YouTube changes something? That is the main problem Spindle solves.
> The YouTube plugin is updated automatically every day, and a bundled cipher service handles YouTube's signature changes.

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

## Why it keeps working

Most self-hosted music bots stop playing YouTube within weeks, because YouTube keeps changing how its player works. Spindle is built to keep up on its own:

- Playback goes through [Lavalink](https://github.com/lavalink-devs/Lavalink) with the [youtube-source](https://github.com/lavalink-devs/youtube-source) plugin. A GitHub Action pins the plugin's newest build every day.
- A bundled [yt-cipher](https://github.com/kikkia/yt-cipher) service deciphers YouTube's signatures, as youtube-source recommends.
- [Renovate](https://docs.renovatebot.com/) keeps Lavalink, yt-cipher, MongoDB and Python dependencies current.
- Every container restarts automatically, and the bot reconnects whenever Lavalink restarts.

## Quick start

You need a Linux machine with Docker and Docker Compose. 2 CPU cores and 2 GB of RAM are enough for a few servers.

```sh
git clone https://github.com/KnottyCord/spindle && cd spindle
cp .env.example .env   # fill in TOKEN, CLIENT_ID and YT_CIPHER_TOKEN
docker compose up -d
```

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
   https://discord.com/oauth2/authorize?client_id=YOUR_APP_ID&scope=bot+applications.commands&permissions=281474980244544
   ```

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
| `.env` | Secrets: Discord token, application ID, cipher token, optional lyrics tokens (`GENIUS_TOKEN`, `MUSIXMATCH_TOKEN`) |
| `settings.json` | Bot behaviour: prefix, embed colours, emojis, controller layout, queue and playlist limits |
| `lavalink/application.yml` | Audio sources and YouTube client settings |

Keep secrets in `.env` only. `settings.json` is committed and holds no secrets.

## Services

| Service | Role |
|---|---|
| `spindle` | the bot (`ghcr.io/knottycord/spindle`) |
| `lavalink` | audio server, with the youtube-source plugin |
| `yt-cipher` | YouTube signature deciphering |
| `mongo` | playlists and server settings |

None of these services publish ports to your network. Everything talks over the internal Docker network, and only outbound connections are made.

## Updating

```sh
git pull && docker compose pull && docker compose up -d
```

`git pull` picks up the latest YouTube plugin pin. `docker compose pull` picks up the newest bot image.
To update without touching the server, use a Docker manager that redeploys from Git, such as [Komodo](https://komo.do) or Portainer.

## Troubleshooting

**YouTube songs won't play or fail to load.**
Run the update command above: a newer youtube-source build usually fixes it. Check `docker compose logs lavalink` for errors.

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
