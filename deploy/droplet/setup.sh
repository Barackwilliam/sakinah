#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 Droplet for Sakinah. Run as root, from the cloned repo:
#   bash /home/sakinah/app/deploy/droplet/setup.sh new.sakinah.co.tz,www.sakinah.co.tz,sakinah.co.tz,admin.sakinah.co.tz
# Safe to run again: every step checks what is already there. Guide: DEPLOY-DROPLET.md
set -euo pipefail
DOMAINS="${1:?Give the domains, comma separated, e.g. new.sakinah.co.tz,www.sakinah.co.tz,sakinah.co.tz}"
APP=/home/sakinah/app; VENV=/home/sakinah/venv; ENVF=/etc/sakinah/env
say() { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }
[ "$(id -u)" = 0 ] || { echo "Run as root."; exit 1; }
[ -d "$APP/.git" ] || { echo "Clone the repo to $APP first (see DEPLOY-DROPLET.md)."; exit 1; }

say "System packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get upgrade -yq
apt-get install -yq python3-venv python3-dev build-essential git nginx certbot python3-certbot-nginx ufw unattended-upgrades

say "Swap (2 GB), so a big pip install cannot run out of memory"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

say "Firewall: only SSH, http and https"
ufw allow OpenSSH >/dev/null; ufw allow 'Nginx Full' >/dev/null; ufw --force enable >/dev/null

say "Python environment"
[ -d "$VENV" ] || runuser -u sakinah -- python3 -m venv "$VENV"
runuser -u sakinah -- "$VENV/bin/pip" install -q --upgrade pip
runuser -u sakinah -- "$VENV/bin/pip" install -q -r "$APP/requirements.txt"

say "Settings file $ENVF"
mkdir -p /etc/sakinah
if [ ! -f "$ENVF" ]; then
  {
    echo "# Sakinah settings. One KEY=value per line, no quotes. Edit with: nano $ENVF"
    echo "PRODUCTION=True"
    echo "DEBUG=False"
    echo "SUPABASE_BUCKET=nusrah-media"
    echo "WATERMARK_TEXT=sakinah.co.tz"
    grep -v '^#' "$APP/deploy/droplet/env.example" | grep -v '^\(ALLOWED_HOSTS\|CSRF_TRUSTED_ORIGINS\)='
    echo "ALLOWED_HOSTS=$DOMAINS"
    echo "CSRF_TRUSTED_ORIGINS=$DOMAINS"
  } > "$ENVF"
fi
chown root:sakinah "$ENVF"; chmod 640 "$ENVF"

say "Service (uvicorn, one process, only reachable through nginx)"
cat > /etc/systemd/system/sakinah.service <<UNIT
[Unit]
Description=Sakinah (uvicorn)
After=network-online.target
Wants=network-online.target

[Service]
User=sakinah
Group=sakinah
WorkingDirectory=$APP
EnvironmentFile=$ENVF
ExecStart=$VENV/bin/uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips 127.0.0.1 --ws-ping-interval 20 --timeout-keep-alive 30
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable sakinah >/dev/null

say "Daily jobs (systemd timers)"
bash "$APP/deploy/droplet/timers.sh"

say "nginx"
NAMES="${DOMAINS//,/ }"
if grep -qs "managed by Certbot" /etc/nginx/sites-available/sakinah; then
  echo "nginx already has HTTPS from certbot: left as it is. To add a domain: certbot --nginx -d <domain>"
else
cat > /etc/nginx/sites-available/sakinah <<NGX
server {
    listen 80;
    listen [::]:80;
    server_name $NAMES;
    client_max_body_size 25M;          # photo uploads

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header Upgrade \$http_upgrade;     # live updates (WebSockets)
        proxy_set_header Connection \$connection_upgrade;
        proxy_read_timeout 3600s;
    }
}
NGX
fi
cat > /etc/nginx/conf.d/websocket-map.conf <<'MAP'
map $http_upgrade $connection_upgrade { default upgrade; '' close; }
MAP
ln -sf /etc/nginx/sites-available/sakinah /etc/nginx/sites-enabled/sakinah
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

say "Deploy command"
ln -sf "$APP/deploy/droplet/deploy.sh" /usr/local/bin/sakinah-deploy
chmod +x "$APP/deploy/droplet/deploy.sh" "$APP/build.sh"

say "Done. Next:"
echo "  1. Fill in the settings:   nano $ENVF"
echo "  2. Build and start:        sakinah-deploy"
echo "  3. HTTPS (after DNS):      certbot --nginx -d new.sakinah.co.tz"
echo "  Outbound IP for Selcom:    $(curl -4 -s https://ifconfig.me || hostname -I | cut -d' ' -f1)"
