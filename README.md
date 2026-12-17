# Anime & Music Discord Bot

Features:
- **Music** — play songs by name or URL (YouTube/SoundCloud via yt-dlp), queue, pause/resume/skip.
- **Anime lookup** — `/anime <name>` pulls title, synopsis, score, genres and next-episode countdown from AniList.
- **Episode notifications** — track specific anime per server and get pinged when a new episode airs.
- **Welcome messages** — greets new members in a channel you choose.
- **Private by default** — only you (and anyone you add to your Developer Team) can invite the bot to a server.

---

## 1. Prerequisites

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html) installed and on your system PATH (required for music playback)
  - Windows: download a build, unzip, add the `bin` folder to PATH
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`

## 2. Create the Discord application

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) → **New Application** → give it a name.
2. Open the **Bot** tab → **Reset Token** → copy the token somewhere safe. Never commit it or share it.
3. Still on the **Bot** tab, under **Privileged Gateway Intents**, enable:
   - **Server Members Intent** (needed for welcome messages)
   - **Message Content Intent** (needed so `!play ...`-style prefix commands work)
   Save changes.

## 3. Make it private

This is the part worth understanding clearly, because Discord's privacy model is simpler (and stricter) than "share a link and only one chosen person can use it":

- On the **Bot** tab, turn **Public Bot** OFF.
- With it off, the bot's install link stops working for *everyone* except members of your application's **Team** (Settings → your application → **Team**). There's no built-in way to hand one specific person a link that works only for them — it's all-or-nothing based on team membership.
- So: if it's just for your own servers, leave it as is. If you want a specific friend to be able to add it to their own server too, invite them as a Team member on the application (they'll need a Discord account and must accept the invite) — then the install link will work for them as well, but still not for random strangers.

## 4. Build the install link

1. Go to the **OAuth2 → URL Generator** tab.
2. Scopes: check `bot` and `applications.commands`.
3. Bot permissions: at minimum check **Send Messages**, **Embed Links**, **Read Message History**, **Connect**, **Speak**. (Or just check **Administrator** if it's only ever going into servers you control.)
4. Copy the generated URL at the bottom and open it (while logged into an account allowed to add the bot) to install it to a server.

## 5. Install & configure

```bash
cd discord-bot
pip install -r requirements.txt
cp .env.example .env
# edit .env and paste your bot token
```

## 6. Run it

```bash
python bot.py
```

Global slash commands can take up to an hour to show up everywhere the first time. To test instantly in one server, run the prefix command `!syncguild` (owner-only) while in that server — it syncs commands to that server immediately.

## 7. Commands

| Command | Description |
|---|---|
| `/join` | Join your current voice channel |
| `/play <name or URL>` | Play or queue a song |
| `/pause`, `/resume` | Pause / resume playback |
| `/skip` | Skip the current song |
| `/nowplaying` | Show what's currently playing |
| `/leave` | Disconnect and clear the queue |
| `/anime <name>` | Look up any anime |
| `/notify channel #channel` | *(admin)* Set the episode-notification channel |
| `/notify add <name>` | *(admin)* Track an anime for new-episode pings |
| `/notify remove <name>` | *(admin)* Stop tracking an anime |
| `/notify list` | List anime currently tracked in this server |
| `/setwelcome #channel` | *(admin)* Set the welcome-message channel |
| `/ping` | Check bot latency |

Every command also works as a `!`-prefixed text command (e.g. `!play some song`), since they're registered as hybrid commands.

## 8. Notes & limitations

- **Episode notifications** poll AniList every 15 minutes, so a ping can lag the real airing time by up to that interval.
- **Screen-sharing a browser into voice chat isn't included.** Discord's "Go Live"/screen-share feature only exists in the user client — it isn't exposed to bot accounts through the official API. The only way to fake it is to automate a real user account (a "self-bot"), which breaks Discord's Terms of Service and risks that account being disabled, so it's intentionally left out here. What the bot *can* do is join a voice channel and play back any audio URL, including a live audio stream — if that covers what you actually needed, it's just a variant of the `/play` command.
- Storage is flat JSON files under `data/` — fine for a single-server or small-scale setup; swap in SQLite/Postgres if you outgrow it.
