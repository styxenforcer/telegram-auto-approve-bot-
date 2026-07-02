#!/data/data/com.termux/files/usr/bin/bash
#
# heartbeat.sh
# Run this via `termux-job-scheduler` or a `cron`-style loop (e.g. inside
# Termux:Boot) so the bot survives Android killing background processes.
#
# Usage:
#   chmod +x heartbeat.sh
#   ./heartbeat.sh &          # run in background
#
# For real persistence across reboots, install Termux:Boot and drop a
# script in ~/.termux/boot/ that calls this file.

APP_NAME="hottyapprovalbot"
CHECK_INTERVAL=60  # seconds

cd "$(dirname "$0")" || exit 1

echo "[heartbeat] watching PM2 process '$APP_NAME' every ${CHECK_INTERVAL}s"

while true; do
  STATUS=$(pm2 jlist 2>/dev/null | grep -o "\"name\":\"$APP_NAME\",\"pm2_env\":{[^}]*\"status\":\"[a-z]*\"" | grep -o '"status":"[a-z]*"' | head -n1 | cut -d'"' -f4)

  if [ "$STATUS" != "online" ]; then
    echo "[heartbeat] $(date '+%Y-%m-%d %H:%M:%S') - '$APP_NAME' not online (status: ${STATUS:-unknown}). Restarting..."
    if pm2 describe "$APP_NAME" >/dev/null 2>&1; then
      pm2 restart "$APP_NAME"
    else
      pm2 start ecosystem.config.js
    fi
    pm2 save
  fi

  sleep "$CHECK_INTERVAL"
done
