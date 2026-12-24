#!/usr/bin/env bash
# Daily jobs on the Droplet, as systemd timers. Run as root; safe to run again (setup.sh and sakinah-deploy call it).
#   sakinah-purge.timer: every day at 03:00 (Dar es Salaam), removes accounts whose 30 days of waiting are over
#   Check:  systemctl list-timers sakinah-purge.timer    Last run:  journalctl -u sakinah-purge -n 20 --no-pager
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

systemctl daemon-reload
systemctl enable --now sakinah-purge.timer >/dev/null
echo "==> Daily timer on: $(systemctl list-timers sakinah-purge.timer --no-legend | awk '{print $1, $2, $3}')"
