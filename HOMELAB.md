# Home lab: Proxmox + Komodo

How Spindle runs on a Proxmox node with Komodo, auto-deploying from this repo.

## What's in the stack (`docker-compose.yml`)
| Service | Purpose |
|---|---|
| `spindle` | the bot (`ghcr.io/knottycord/spindle`, built by CI) |
| `lavalink` | audio server; plays YouTube through the youtube-source plugin |
| `yt-cipher` | deciphers YouTube signatures; youtube-source's maintainer says to use one |
| `mongo` | playlists and settings |

Only outbound traffic; no ports are published.

## How it stays working
- YouTube breakage is fixed in the **youtube-source plugin**, not in the bot.
  CI checks for a new plugin snapshot every day (06:17 UTC) and publishes a new `spindle-lavalink` image when one appears.
  To force it: *Actions → CI → Run workflow*.
- **Renovate** opens PRs for Lavalink, yt-cipher, Mongo and pip updates.
  Lavalink and yt-cipher updates and pip patches merge themselves once CI passes, and every merge publishes new images.
- **Komodo** pulls new images (stack *Poll for Updates* + *Auto Update*) and redeploys when `main` changes (scheduled procedure).
- The bot uses `reconnect_strategy: Always`, so it reconnects whenever Lavalink restarts.
  Every container has `restart: unless-stopped`.
- If playback breaks anyway, the bot DMs the Discord application's owner (`cogs/health.py`).

## 1. Docker VM on a Proxmox node
Use a VM, not an LXC: Docker and MongoDB behave better there.

1. Create an Ubuntu 26.04 LTS VM (cloud image): 4 vCPU, 8 GB RAM, 64 GB disk, *Start at boot* on.
   **Set CPU type to `host`.** MongoDB 5+ needs AVX, and Proxmox's default `x86-64-v2-AES` hides it, so Mongo would crash-loop.
2. Give it a static IP or a DHCP reservation.
3. Install Docker inside the VM:
   ```sh
   curl -fsSL https://get.docker.com | sh
   ```

## 2. Komodo
On the VM, follow https://komo.do/docs/setup/mongo (Core plus Periphery in one compose file). The UI runs on `http://<vm-ip>:9120`.

## 3. Deploy this stack
1. **Stacks → New Stack**, named `spindle` (the compose file also sets `name: spindle`):
   - Server: the one running Periphery on this VM.
   - Git repo mode: provider `github.com`, repo `KnottyCord/spindle`, branch `main`, file `docker-compose.yml`.
   - Environment: `.env.example` with real values filled in, **without** the `COMPOSE_PROFILES=autoupdate` line.
     Komodo is the updater here; running the built-in one as well would make two things redeploy the same stack.
2. Deploy, then watch `spindle` and `lavalink` in the logs.
3. Image updates: in the stack's **Config**, turn on **Poll for Updates** *and* **Auto Update**, then **Save**.
   This is what picks up new YouTube plugin builds and bot releases.
   - Poll alone only marks an update as available; without Auto Update nothing redeploys until you click *Deploy*.
   - Leave **Full Stack Auto Update** off: it would restart the bot and database whenever any image changes.
   - Komodo checks once an hour (`KOMODO_RESOURCE_POLL_INTERVAL=1-hr`), so a new release goes live within the hour.
4. Repo changes: a GitHub webhook can't reach a LAN box, so create a **Procedure** with one stage
   *Deploy Stack If Changed* → `spindle`, scheduled every hour.

## 4. Renovate
Install https://github.com/apps/renovate on `KnottyCord/spindle`, then merge the onboarding PR it opens.

## Discord app
1. In https://discord.com/developers/applications, create an app and add a bot.
2. Turn on the **Message Content** intent. The `?` prefix commands need it.
3. Invite the bot with the `bot` and `applications.commands` scopes.
4. Put the bot token in `TOKEN` and the application ID in `CLIENT_ID`.

## If YouTube still fails
1. Force a fresh Lavalink image: *Actions → CI → Run workflow*, then *Pull* and *Deploy* the stack in Komodo.
2. Check `docker logs lavalink` for `All clients failed`, cipher errors or "sign in to confirm you're not a bot".
3. As a last resort, sign youtube-source in with a **burner** Google account (it can get banned):
   copy `lavalink/application.yml` to the VM, uncomment the `oauth` block, and mount it over
   `/opt/Lavalink/application.yml` on the `lavalink` service.
