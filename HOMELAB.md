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
  The `youtube-snapshot.yml` GitHub Action pins the newest plugin snapshot every day.
  It runs at 06:17 UTC, or on demand from Actions → *Run workflow*.
- **Renovate** opens PRs for Lavalink, yt-cipher, Mongo and pip updates.
  Lavalink and yt-cipher updates and pip patches merge themselves once CI passes.
- **Komodo** redeploys whenever `main` changes. A plugin bump changes the Lavalink service definition, so Compose recreates Lavalink.
- The bot uses `reconnect_strategy: Always`, so it reconnects whenever Lavalink restarts.
  Every container has `restart: unless-stopped`.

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
1. **Settings → Git accounts**: add a GitHub fine-grained token with *Contents: read* on `KnottyCord/spindle`.
2. **Stacks → New Stack** (git repo mode):
   - repo `KnottyCord/spindle`, branch `main`, file `docker-compose.yml`
   - Environment: `.env.example` with real values filled in
   - While the repo/image is private: **Settings → Registry accounts** → add `ghcr.io` with a token that has `read:packages`.
3. Deploy, then watch `spindle` and `lavalink` in the logs.
4. Auto-redeploy: a GitHub webhook can't reach a LAN box, so use polling instead.
   Create a **Procedure** with one stage *Deploy Stack If Changed* → this stack, scheduled every 15 minutes.
   Check the exact execution name in your Komodo version.
   Also turn on the stack's **Poll for Updates** and **Auto Update**, so new `spindle` images get pulled.

## 4. Renovate
Install https://github.com/apps/renovate on `KnottyCord/spindle`, then merge the onboarding PR it opens.

## Discord app
1. In https://discord.com/developers/applications, create an app and add a bot.
2. Turn on the **Message Content** intent. The `?` prefix commands need it.
3. Invite the bot with the `bot` and `applications.commands` scopes.
4. Put the bot token in `TOKEN` and the application ID in `CLIENT_ID`.

## If YouTube still fails
1. Run the snapshot workflow by hand: *Actions → Bump youtube-source snapshot → Run workflow*.
2. Check `docker logs lavalink` for cipher or "sign in to confirm" errors.
3. As a last resort, enable OAuth in `lavalink/application.yml` with a **burner** Google account. It can get banned.
