# GK GS QUIZ BOT (@HottyApprovalBot)

Telegram group gatekeeper bot: verifies join requests against a Firebase
blacklist before approving them, and gives the owner a hidden `/admin`
dashboard.

## Project layout

```
hottyapprovalbot/
├── main.py               # entry point, registers all handlers
├── handlers.py            # join-request, verification, admin logic
├── firebase_db.py         # Realtime Database wrapper (async-safe)
├── keyboards.py            # inline keyboard layouts
├── config.py                # env loading, constants, logging setup
├── requirements.txt
├── .env.example
├── ecosystem.config.js      # PM2 process definition
├── heartbeat.sh              # Termux persistence watchdog
└── logs/                       # created at runtime (rotated bot.log + pm2 logs)
```

## 1. Prerequisites

- A Telegram bot token from [@BotFather](https://t.me/BotFather).
  - Enable **Group Privacy = off** if you want it to see join requests properly,
    and make sure the bot is an **admin** in the target group with
    "Add Users" / "Approve join requests" permission.
- A Firebase project with **Realtime Database** enabled.
  - Generate a service-account key: Firebase Console → Project Settings →
    Service Accounts → Generate new private key. Save it as
    `firebase-credentials.json` in this folder (never commit it).
- Termux (Android) with Node.js and Python 3.10+ installed:
  ```bash
  pkg update && pkg upgrade
  pkg install nodejs python git
  npm install -g pm2
  ```

## 2. Setup

```bash
cd hottyapprovalbot
cp .env.example .env
# edit .env: BOT_TOKEN, OWNER_ID, FIREBASE_DB_URL, FIREBASE_CREDENTIALS_PATH
pip install -r requirements.txt --break-system-packages   # Termux/PRoot may need this flag
```

Seed initial Firebase settings (optional — the bot defaults auto_approve to
off and status to "Online" automatically, but you can pre-create nodes in
the Firebase console if you prefer):

```json
{
  "settings": { "auto_approve": false, "status": "Online" },
  "blacklist": {},
  "authorized_users": {},
  "pending_requests": {}
}
```

To blacklist a user, add their numeric Telegram user ID under `blacklist`
with value `true`.

## 3. Run it

**Foreground (for testing):**
```bash
python3 main.py
```

**Production, under PM2:**
```bash
pm2 start ecosystem.config.js
pm2 save
pm2 startup   # follow the printed instructions to persist across reboots
```

**Termux persistence (recommended):**
Android will kill background processes to save battery/memory. To recover
automatically:
1. Install the **Termux:Boot** app from F-Droid so scripts in
   `~/.termux/boot/` run after device reboot.
2. Add a boot script that starts PM2 and the heartbeat watchdog, e.g.
   `~/.termux/boot/start-bot.sh`:
   ```bash
   #!/data/data/com.termux/files/usr/bin/bash
   cd ~/hottyapprovalbot
   pm2 resurrect
   nohup ./heartbeat.sh >> logs/heartbeat.log 2>&1 &
   ```
3. `chmod +x ~/.termux/boot/start-bot.sh`
4. Also disable battery optimization for Termux in Android settings so the
   OS is less aggressive about killing it.

`heartbeat.sh` polls PM2 every 60s and restarts the bot process if PM2
reports it isn't `online`. It's a supplement to PM2's own `autorestart`,
not a replacement — PM2 handles ordinary crashes; the heartbeat handles PM2
losing track of the process entirely (e.g. after Android kills the whole
Termux session).

## 4. How the flow works

1. A user sends a join request to the group → `ChatJoinRequest` fires.
2. The bot DMs them an "ACCESS GATEWAY" message with **Verify Identity** /
   **View Rules** buttons. (This requires the user to have started a DM
   with the bot at some point — Telegram won't let bots message users who
   never opened a chat with them. If the DM fails, the request stays
   pending in Firebase and you can review it from `/admin`.)
3. Tapping **Verify Identity** checks the `blacklist` node:
   - Blacklisted → `decline_chat_join_request()` + "Access Denied" message.
   - Not blacklisted → `approve_chat_join_request()`, logs to
     `authorized_users`, and sends the final confirmation DM with the
     group/channel/support links.
4. `/admin` (silently ignored for anyone whose Telegram ID isn't
   `OWNER_ID`) shows a live dashboard: authorized/pending counts, system
   status, and buttons to toggle auto-approve, broadcast a message to all
   authorized users, or clear the pending-request log.

## 5. Notes & caveats

- **Auto-approve toggle**: when on, join requests are approved immediately
  without the verification DM, and the blacklist check is skipped entirely.
  Use it only when you trust incoming traffic (e.g. temporarily during a
  known-good campaign) — leave it off for normal gatekeeping.
- **Broadcast**: captured via a simple in-memory "awaiting" flag scoped to
  the owner ID, so it doesn't interfere with normal group/DM traffic from
  other users. It does not survive a process restart — if you restart the
  bot mid-broadcast-setup, just press "Broadcast Message" again.
- **Logging**: rotates at 2MB with 3 backups (`logs/bot.log`) to stay
  within Termux storage limits, plus separate PM2-managed stdout/stderr
  logs.
- Firebase Admin SDK calls are synchronous; they're dispatched through
  `loop.run_in_executor` so they never block the bot's asyncio event loop.
