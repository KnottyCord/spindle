# Spindle

A self-hosted Discord music bot that runs entirely in Docker. There is no public instance: you run your own.

- Slash and prefix commands, with a button controller
- YouTube, YouTube Music, SoundCloud, Twitch, Bandcamp, Vimeo and direct links
- Saved playlists, lyrics, audio effects, many languages
- **Stays working.** YouTube playback is kept current automatically:
  - the youtube-source plugin is pinned daily to its newest build
  - a bundled [yt-cipher](https://github.com/kikkia/yt-cipher) handles YouTube's signature changes
  - the bot reconnects on its own whenever Lavalink restarts

## Quick start
You need a Linux box with Docker. On Proxmox, give the VM **CPU type `host`**, because MongoDB needs AVX.

```sh
git clone https://github.com/KnottyCord/spindle && cd spindle
cp .env.example .env   # fill in TOKEN, CLIENT_ID, YT_CIPHER_TOKEN
docker compose up -d
```

### Setting up the Discord bot
1. Create an application at https://discord.com/developers/applications and add a bot.
2. Enable the **Message Content** intent.
3. Invite the bot with the `bot` and `applications.commands` scopes.
4. Copy the bot token into `TOKEN` and the application ID into `CLIENT_ID`.

To tweak bot behaviour, edit `settings.json`: prefix, controller layout, emojis, limits.

### Updating
```sh
git pull && docker compose pull && docker compose up -d
```
`git pull` picks up the daily YouTube plugin pin. `docker compose pull` picks up the new bot image.

| Service | Role |
|---|---|
| `spindle` | the bot (`ghcr.io/knottycord/spindle`) |
| `lavalink` | audio server, with the youtube-source plugin |
| `yt-cipher` | YouTube signature deciphering |
| `mongo` | playlists and settings |

None of these services publish ports to your network.

To run it on Proxmox with Komodo and auto-deploy, see [HOMELAB.md](HOMELAB.md).

## Credits
Spindle started from [Vocard](https://github.com/ChocoMeow/Vocard) by ChocoMeow (MIT).
It is independent and not affiliated with Vocard.
