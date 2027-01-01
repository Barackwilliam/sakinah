#!/usr/bin/env bash
# Build step (Render, and the DigitalOcean Droplet through deploy/droplet/deploy.sh): install packages, collect static files, update the database.
set -o errexit

# --- the steps the site cannot run without: a failure here stops the deploy, and the host keeps serving the old build
pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py ensure_admin

# --- starter content and housekeeping
# These only add what is missing, so a failure must never stop the deploy: migrate has already changed the database,
# and aborting here would leave the old code serving a newer database - every page that touches a new column then 500s.
optional() {
  echo "--> $*"
  if ! "$@"; then
    echo "WARNING: '$*' failed. The deploy continues, because the site works without it." >&2
    echo "         Fix it when you can, then deploy again." >&2
  fi
}

# Starter content and demo data (sample members, events, vendors, articles). OFF by default: the live site is already filled,
# and running it on every deploy put back demo data that had been deleted. For a brand-new site, run it once by hand
# (python manage.py seed) or set SEED_ON_DEPLOY=True for the first deploy only. Content the live site needs goes in a data migration.
if [ "${SEED_ON_DEPLOY:-False}" = "True" ]; then optional python manage.py seed; else echo "--> seed skipped (SEED_ON_DEPLOY is not True)"; fi
# Render's disk is wiped on each deploy; put back starter images the database still points to (no-op with Supabase Storage).
optional python manage.py restore_media
# Small copies of member photos, for cards and avatars. Skips the ones already made.
optional python manage.py make_thumbs
# Stamp the watermark on pictures stored before it was switched on (only needed once, with Supabase Storage). Skips pictures already stamped.
if [ "${WATERMARK_EXISTING:-False}" = "True" ]; then optional python manage.py watermark_images; fi
