#!/usr/bin/env bash
# Daily jobs on the Droplet, as systemd timers. Run as root; safe to run again (setup.sh and sakinah-deploy call it).
#   sakinah-purge.timer: every day at 03:00 (Dar es Salaam), removes accounts whose 30 days of waiting are over
#   Check:  systemctl list-timers sakinah-purge.timer    Last run:  journalctl -u sakinah-purge -n 20 --no-pager
#   sakinah-autodeploy.timer: every 2 minutes, deploys main when a PR was merged (autodeploy.sh)
#   Check:  systemctl list-timers sakinah-autodeploy.timer    Log:  journalctl -u sakinah-autodeploy -n 50 --no-pager
set -euo pipefail
APP=/home/sakinah/app; VENV=/home/sakinah/venv; ENVF=/etc/sakinah/env
[ "$(id -u)" = 0 ] || { echo "Run as root."; exit 1; }

cat > /etc/systemd/system/sakinah-purge.service <<UNIT
[Unit]
Description=Sakinah: delete accounts whose 30 days of waiting are over
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=sakinah
Group=sakinah
WorkingDirectory=$APP
EnvironmentFile=$ENVF
ExecStart=$VENV/bin/python manage.py purge_deleted_accounts
UNIT

cat > /etc/systemd/system/sakinah-purge.timer <<'UNIT'
[Unit]
Description=Sakinah: daily removal of accounts waiting to be deleted

[Timer]
OnCalendar=*-*-* 03:00:00 Africa/Dar_es_Salaam
Persistent=true
RandomizedDelaySec=10min

[Install]
WantedBy=timers.target
UNIT

cat > /etc/systemd/system/sakinah-autodeploy.service <<UNIT
[Unit]
Description=Sakinah: deploy main when a PR was merged
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/bin/bash $APP/deploy/droplet/autodeploy.sh
TimeoutStartSec=30min
UNIT

cat > /etc/systemd/system/sakinah-autodeploy.timer <<'UNIT'
[Unit]
Description=Sakinah: look for a merged PR every 2 minutes

[Timer]
OnBootSec=3min
OnUnitInactiveSec=2min

[Install]
WantedBy=timers.target
UNIT

systemctl daemon-reload
systemctl enable --now sakinah-purge.timer >/dev/null
systemctl enable --now sakinah-autodeploy.timer >/dev/null
echo "==> Daily timer on: $(systemctl list-timers sakinah-purge.timer --no-legend | awk '{print $1, $2, $3}')"
if [ -e /etc/sakinah/autodeploy-off ]; then
  echo "==> Automatic deploy: OFF (rm /etc/sakinah/autodeploy-off to turn it on)"
else
  echo "==> Automatic deploy: ON (merge into main goes live in about 2 minutes)"
fi
