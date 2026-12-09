# Getting started with Spindle (beginner guide)

This guide takes you from nothing to a working music bot in your Discord server, one step at a time.
You don't need to know Docker or Linux. Copy each command exactly, and you'll be fine.
It takes about 30 minutes.

**What you are setting up:** Spindle is a program that runs on a computer you own (or rent) and logs in to Discord as a bot.
That computer has to stay on: when it's off, the bot is offline.

---

## What you need

- **A computer that stays on**, running **Ubuntu** (a free version of Linux). Any of these work:
  - an old PC or laptop, or a mini PC,
  - a virtual machine on a home server (for example on Proxmox, see [HOMELAB.md](HOMELAB.md)),
  - a rented server (a "VPS") from any hosting company, around $5 a month.

  It needs an Intel or AMD processor, 2 GB of memory or more, and 10 GB of free disk space.
  Raspberry Pi and other ARM boards are not supported yet.
- **A Discord account**, with permission to add bots to your server (you need the *Manage Server* permission).
- About 30 minutes.

> **Only have a Windows PC?** You can install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and follow the
> same steps in PowerShell, but the bot only runs while your PC is on and awake. A small always-on Linux machine is better.

---

## Step 1: Create your bot in Discord

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) and sign in.
2. Click **New Application** (top right), name it (for example *Spindle*), accept the terms, and click **Create**.
3. You land on **General Information**. Find **Application ID** and click **Copy**.
   Paste it into a note on your computer: this is your **CLIENT_ID**.
4. In the left menu, click **Bot**.
5. Click **Reset Token**, confirm, and click **Copy**. Paste it into your note: this is your **TOKEN**.
   > ⚠️ The token is the bot's password. Never share it or post it anywhere. If it leaks, click Reset Token again.
6. On the same page, scroll to **Privileged Gateway Intents** and turn on **Message Content Intent**. Click **Save Changes**.

---

## Step 2: Connect to your Linux computer

You type commands into the Linux computer through a **terminal**.

- **If you are sitting at the Linux computer:** open the *Terminal* app.
- **From a Windows PC:** open **PowerShell** (press the Windows key, type `powershell`, press Enter) and connect with
  ```
  ssh yourname@192.168.1.50
  ```
  Use your Linux username and that computer's IP address. Type `yes` if asked, then your Linux password.
  (While you type a password, nothing appears on screen. That's normal.)

To paste in a terminal, use **right-click** (PowerShell) or **Ctrl+Shift+V** (Linux terminal).

---

## Step 3: Install Docker

**Docker** runs programs in sealed boxes called *containers*, so Spindle can't mess up your computer and is easy to update or remove.

Paste these commands one at a time, pressing Enter after each:

```sh
curl -fsSL https://get.docker.com | sudo sh
```
It asks for your password, then installs for a minute or two.

```sh
sudo usermod -aG docker $USER
```
This lets you use Docker without typing `sudo` every time.

Now **log out and back in**: type `exit`, then connect again like in Step 2. Check that it works:
```sh
docker run --rm hello-world
```
You should see *Hello from Docker!* If you see "permission denied", you didn't log out and back in.

---

## Step 4: Download Spindle

```sh
mkdir spindle && cd spindle
curl -fsSLO https://raw.githubusercontent.com/KnottyCord/spindle/main/docker-compose.yml
curl -fsSL https://raw.githubusercontent.com/KnottyCord/spindle/main/.env.example -o .env
```

This creates a `spindle` folder with two files:
- `docker-compose.yml`: the recipe that says which containers to run. You don't need to change it.
- `.env`: your private settings. You fill it in next.

---

## Step 5: Fill in your settings

First, create a random password for an internal service:
```sh
openssl rand -hex 24
```
It prints a long line of letters and numbers. Copy it into your note.

Open the settings file in a simple text editor:
```sh
nano .env
```

Use the arrow keys to move. Fill in the three lines like this, with **no spaces** around the `=`:
```
TOKEN=your bot token from Step 1
CLIENT_ID=your application ID from Step 1
YT_CIPHER_TOKEN=the random line you just created
```

Leave `COMPOSE_PROFILES=autoupdate` as it is: it turns on automatic updates.
The lyrics lines are optional, so you can leave them empty.

Save and close: press **Ctrl+O**, then **Enter** to save, then **Ctrl+X** to exit.

---

## Step 6: Start Spindle

```sh
docker compose up -d
```

The first start downloads about 2 GB, so give it a few minutes. When your prompt comes back, check that the bot logged in:
```sh
docker compose logs -f spindle
```
Wait until you see a line like `Logging As Spindle#1234`. Then press **Ctrl+C** to stop watching the log. The bot keeps running.

---

## Step 7: Invite the bot and play music

Open this link in your browser, after replacing `YOUR_APP_ID` with your application ID from Step 1:
```
https://discord.com/oauth2/authorize?client_id=YOUR_APP_ID&scope=bot+applications.commands&permissions=281474980244672
```
Pick your server and click **Authorize**.

In Discord, join a voice channel and type `/play` followed by a song name, for example `/play never gonna give you up`.
Slash commands can take a few minutes to appear the very first time.

**🎉 You're done.**

---

## Living with your bot

### Updates happen by themselves
Every 6 hours, Spindle checks for newer versions and installs them, including the YouTube fixes it needs to keep playing.
You don't have to do anything. To update right away:
```sh
cd ~/spindle && docker compose pull && docker compose up -d
```

### The bot tells you when something is wrong
If songs keep failing, or the bot loses its audio server, Spindle sends **you** (the owner of the Discord application) a private message,
and another one when it works again.
For these messages to reach you, you must share a server with the bot, and allow direct messages from that server's members
(right-click the server icon → **Privacy Settings**).

To turn the messages off, change `"health_alerts": true` to `false` in `settings.json` (see *Changing bot settings* below).

### Everyday commands
Run these inside the `spindle` folder (`cd ~/spindle` first):

| To... | Type |
|---|---|
| See if everything is running | `docker compose ps` |
| Watch the bot's log | `docker compose logs -f spindle` (Ctrl+C to stop watching) |
| Restart everything | `docker compose restart` |
| Stop the bot | `docker compose down` |
| Start it again | `docker compose up -d` |

Spindle starts by itself when the computer reboots, as long as Docker is installed (it is, after Step 3).

### Changing bot settings
Settings such as the command prefix, colors, emojis and queue limits live in `settings.json`:
```sh
curl -fsSLO https://raw.githubusercontent.com/KnottyCord/spindle/main/settings.json
nano settings.json
```
Then open `docker-compose.yml` with `nano`, find this line under `spindle:` → `volumes:`, and remove the `#` in front of it, keeping the spaces:
```
      # - ./settings.json:/app/settings.json:ro
```
Save, then apply with `docker compose up -d`.

### Playing in two voice channels at once (helper bots)
A Discord bot can only be in one voice channel per server. If your server wants music in two channels at the same time,
give Spindle a helper: a second bot account that only joins voice. You still use the main bot's commands. When the main bot
is already playing in another channel, a free helper joins your channel instead.

1. In the [Discord Developer Portal](https://discord.com/developers/applications), click **New Application** and name it, for example *Spindle 2*.
2. Click **Bot**, then **Reset Token**, and copy the token into your note. (A helper doesn't need Message Content Intent.)
3. Click **General Information** and copy this application's **Application ID**.
4. Invite the helper to your server with this link, replacing `HELPER_APP_ID` with the ID from step 3:
   ```
   https://discord.com/oauth2/authorize?client_id=HELPER_APP_ID&scope=bot&permissions=281474979857408
   ```
5. Open `.env` with `nano .env` and add the token:
   ```
   HELPER_TOKENS=the helper's token
   ```
   For more helpers, put a comma between the tokens, with no spaces.
6. Apply with `docker compose up -d`. In `docker compose logs spindle` you'll see a `Logging As` line for each bot.

People in the helper's channel can use the same commands as usual (`/skip`, `/queue`, ...); Spindle sends them to the bot in their channel.

### A channel where you just type song names
Pick a text channel (for example `#music`) and type `/settings setupchannel channel:#music`.
Leave out `channel:` and the bot makes a new one called `spindle-song-requests`.
In that channel, anyone can type a song name or paste a link (no `/play` needed) and it gets queued.
The channel stays clean: what people type disappears right away, and the bot's replies after 10 seconds.
The bot needs **Manage Messages** in that channel. Deleted the channel? Just run the command again.

### Spotify as a device (experimental)
Spindle can show up as a speaker in your Spotify app, so you can play your own Spotify into a voice channel.
It's **off by default**: it needs **Spotify Premium**, and streaming Spotify to other people is against Spotify's terms,
so your Spotify account could be restricted. If you accept that:

1. Open `.env` with `nano .env`, change `SPOTIFY_CONNECT=false` to `SPOTIFY_CONNECT=true`, save, and run `docker compose up -d`.
2. In Discord, type `/spotify connect` (you only do this once).
3. The bot shows a code. Tap **Pair with Spotify** (or go to **spotify.com/pair** and type the code), then approve.
4. From now on, whenever you want it: join a voice channel, open Spotify, tap the **devices** icon (the little speaker)
   and choose the bot. It joins your voice channel by itself.

Type `/spotify disconnect` to stop, or `/spotify logout` to unlink your Spotify account.
Friends can do the same with their own Spotify: each person links their own account. Only one person can stream
in a server at a time.

### Removing Spindle
```sh
cd ~/spindle && docker compose down -v && cd .. && rm -r spindle
```
`-v` also deletes saved playlists and settings. Leave it out to keep them.

---

## Something isn't working?

See [Troubleshooting](README.md#troubleshooting) in the README. The most common fixes:
- **Bot is offline:** run `docker compose ps`. If something says *Restarting* or *Exited*, check its log, for example `docker compose logs lavalink`.
- **`set TOKEN` error when starting:** a line in `.env` is empty or has spaces around `=`. Open it again with `nano .env`.
- **Bot won't log in, log mentions "privileged intents":** you missed Step 1, item 6.
- **Songs don't play:** update right away (see above). If it still fails, [open an issue](https://github.com/KnottyCord/spindle/issues) with the output of `docker compose logs --tail 100 lavalink`.

---

## Words you'll see

| Word | Meaning |
|---|---|
| **Terminal** | A window where you type commands instead of clicking. |
| **Docker** | Software that runs programs in isolated *containers*. |
| **Container** | One running program in its own box: Spindle uses four (the bot, Lavalink, yt-cipher, MongoDB). |
| **Image** | The downloadable package a container is made from. Updating means downloading newer images. |
| **docker compose** | Starts and stops all four containers together, using `docker-compose.yml`. |
| **Lavalink** | The audio server that actually streams the music into Discord. |
| **yt-cipher** | A helper that keeps up with YouTube's anti-bot changes. |
| **MongoDB** | The database that stores playlists and server settings. |
| **.env** | A file with your private settings (tokens). Never share it. |
