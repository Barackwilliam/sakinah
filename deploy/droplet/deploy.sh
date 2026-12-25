#!/usr/bin/env bash
# Update the site on the Droplet: pull main, build (build.sh: packages, static files, migrate...), restart.
# Run as root:  sakinah-deploy     (sakinah-autodeploy.timer also runs it after each merge into main)
set -euo pipefail
# Everything is inside main() so bash reads the whole file before running it: the git pull below can change this file.
main() {
APP=/home/sakinah/app; VENV=/home/sakinah/venv; ENVF=/etc/sakinah/env
[ "$(id -u)" = 0 ] || { echo "Run as root (sudo sakinah-deploy)."; exit 1; }
if [ "${SAKINAH_DEPLOY_LOCKED:-}" != 1 ]; then   # autodeploy.sh holds the lock already
  exec 9>/run/sakinah-deploy.lock
  flock -n 9 || { echo "Another deploy is running (maybe the automatic one). Wait a minute and try again."; exit 1; }
fi
cd "$APP"
echo "==> Pulling main"
runuser -u sakinah -- git -C "$APP" pull --ff-only origin main
echo "==> Building"
# The settings file is read line by line and exported as it is (no shell parsing), so values with & ? < > stay intact.
runuser -u sakinah -- env -i HOME=/home/sakinah PATH="$VENV/bin:/usr/local/bin:/usr/bin:/bin" ENVF="$ENVF" bash -c '
  set -e
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in ""|\#*) ;; *=*) export "$line" ;; esac
  done < "$ENVF"
  cd /home/sakinah/app && ./build.sh'
echo "==> Restarting"
systemctl restart sakinah
bash "$APP/deploy/droplet/timers.sh"     # daily jobs (systemd timers); safe to run every time
for i in $(seq 1 20); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $(grep '^ALLOWED_HOSTS=' "$ENVF" | cut -d= -f2 | cut -d, -f1)" \
         -H 'X-Forwarded-Proto: https' http://127.0.0.1:8000/ || true)
  if [ "$code" = 200 ]; then
    mkdir -p /var/lib/sakinah-autodeploy     # what is live, so the automatic deploy does not deploy it again
    runuser -u sakinah -- git -C "$APP" rev-parse HEAD > /var/lib/sakinah-autodeploy/live
    echo "==> Site is up (200)"; exit 0
  fi
  sleep 1
done
echo "!! The site did not answer 200 (last: $code). Look at: journalctl -u sakinah -n 50 --no-pager"; exit 1
}
main "$@"; exit
