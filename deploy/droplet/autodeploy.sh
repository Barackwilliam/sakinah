#!/usr/bin/env bash
# Automatic deploy: sakinah-autodeploy.timer runs this every 2 minutes (installed by timers.sh).
# When main on GitHub has a commit the Droplet does not have yet (a merged PR), it runs deploy.sh (= sakinah-deploy).
# It only reads from GitHub with the Droplet's read-only deploy key: no secret in GitHub, no new open port.
#   Turn off:  touch /etc/sakinah/autodeploy-off      Turn on again:  rm /etc/sakinah/autodeploy-off
#   Log:       journalctl -u sakinah-autodeploy -n 50 --no-pager
# A commit whose deploy fails is tried 3 times at most (2 minutes apart), then it waits for a new commit
# or a manual sakinah-deploy, so a broken build does not run every 2 minutes.
set -euo pipefail
# Everything is inside main() so bash reads the whole file before running it: deploy.sh pulls main,
# which can change this file while it runs.
main() {
  local APP=/home/sakinah/app STATE=/var/lib/sakinah-autodeploy live remote tried=0
  [ "$(id -u)" = 0 ] || { echo "Run as root."; exit 1; }
  [ -e /etc/sakinah/autodeploy-off ] && exit 0
  exec 9>/run/sakinah-deploy.lock
  flock -n 9 || exit 0                   # a deploy (manual or automatic) is already running
  mkdir -p "$STATE"
  runuser -u sakinah -- git -C "$APP" fetch -q origin main
  remote=$(runuser -u sakinah -- git -C "$APP" rev-parse origin/main)
  # The last commit that deployed fine (deploy.sh writes it); the first time, what the Droplet has now.
  [ -s "$STATE/live" ] || runuser -u sakinah -- git -C "$APP" rev-parse HEAD > "$STATE/live"
  live=$(cat "$STATE/live")
  [ "$remote" = "$live" ] && exit 0
  if [ "$(cut -d' ' -f1 "$STATE/tries" 2>/dev/null || true)" = "$remote" ]; then
    tried=$(cut -d' ' -f2 "$STATE/tries")
  fi
  [ "$tried" -ge 3 ] && exit 0           # failed 3 times: wait for a new commit or a manual sakinah-deploy
  echo "$remote $((tried + 1))" > "$STATE/tries"
  echo "==> New commit on main: ${remote:0:7} (live: ${live:0:7}). Deploying, try $((tried + 1)) of 3."
  if SAKINAH_DEPLOY_LOCKED=1 bash "$APP/deploy/droplet/deploy.sh"; then
    rm -f "$STATE/tries"
    echo "==> Automatic deploy of ${remote:0:7} done."
  else
    echo "!! Automatic deploy of ${remote:0:7} failed (try $((tried + 1)) of 3). Look above for the error."
    exit 1
  fi
}
main "$@"; exit
