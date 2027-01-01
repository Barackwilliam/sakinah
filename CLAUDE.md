# CLAUDE.md — Sakinah

This file is the project's "memory". It is read automatically at the start of every session. It is the main source of truth about this project: read it first, trust it, and keep it accurate.

## 🔒 Standing rules (Claude: read and follow these every session)

### A. Start of a session
- Read this whole file before doing anything.
- Give a 3–5 line summary of where things stand and the next step, then ask what to start with. Do not start work until the user replies.
- Do not read files without a reason. Read only what the task needs, to save tokens.

### B. During work
- Follow the Key decisions and Conventions below. Do not re-argue them without a reason.
- If you want to do something that goes against this file, ask first.
- Before large changes (deleting files, changing the database schema, changing the stack, installing new dependencies), explain the plan briefly and wait for approval.
- When a task has several steps, do them one at a time and confirm each one works.
- Keep answers short and direct. Do not repeat whole files when only a few lines changed.

### C. Updating this file (automatically)
- Whenever a whole piece of work is finished (a feature, bug fix, refactor or structural change), update this file BEFORE committing, and include the change in that same commit.
- Sections to update:
  - Current state: add what is done, remove what is out of date.
  - Next steps: remove finished items, add new ones, order by priority.
  - Key decisions: add a new decision with its reason (one line).
  - Known bugs: add new ones, remove fixed ones.
  - Stack / Structure / Commands / Env vars: if they changed.
- Do not update it for every small change (a typo, one line). Only for finished work.
- When the user says "tumemaliza" (we're done), do a final update, commit, push, then briefly show what changed.

### D. Quality of this file
- Write the current state only, not history (no "today we did…").
- Keep it under about 200 lines. When it gets close, shorten it and remove outdated detail.
- Do not touch sections that have not changed.
- NEVER put passwords, API keys, tokens or personal data in here.

### E. Git
- Commit messages must be clear, e.g. `feat: add Google login`, `fix: correct price calculation`.
- Do not push to main directly. See Conventions.
- Do not commit `.env` or files that hold secrets.

## 📌 What the project is
Sakinah (sakinah.co.tz) is a Tanzanian marriage-matchmaking site built on Islamic and family values. Members find a spouse through profiles, messages and calls. The same site also has a marketplace for wedding services (adverts and banners), honeymoon destinations, events and articles. The aim is a trustworthy place to find a spouse and plan a nikah, paid for through Pesapal.

## 🛠️ Tech stack
- **Language:** Python 3.12, with plain HTML/CSS/JS (no build step).
- **Frontend:** Django templates, hand-written CSS (`static/css/*.css`), small vanilla JS.
- **Backend:** Django 5+, served as ASGI by uvicorn; Django Channels carries live updates over WebSockets (`core/live.py`).
- **Database:** Postgres on Supabase in production (`DATABASE_URL`, psycopg 3 with a small connection pool), SQLite locally.
- **Auth:** Django auth (members, advertisers, staff), with email verification by code or link.
- **Hosting:** moving from Render (`render.yaml`) to a DigitalOcean Droplet (Ubuntu 24.04, nginx + systemd, `deploy/droplet/`, guide `DEPLOY-DROPLET.md`); both run `build.sh`. Media is stored in Supabase Storage (S3), static files are served by WhiteNoise.
- **External services:**
  - Pesapal API 3.0 (payments)
  - Brevo or Resend (email)
  - Cloudflare TURN (calls)
  - OpenCV YuNet (finds faces and eyes, to mask eyes in photos)

## 📁 Project structure
```
config/      # settings, urls, wsgi
core/        # main models (Member, Plan, Payment, Advert, Article, Event, honeymoon, banners, ads), public views, pesapal.py, verify.py, seed data, translation registries
members/     # member area: dashboard, matches, messages, calls, membership, help
dashboard/   # admin dashboard (admin.sakinah.co.tz): manage resources, payments, communication
templates/   # public templates, advertise/, honeymoon/, payments/, registration/, partials/
static/      # css/, js/, img/, icons.svg
locale/      # en, sw, ar, fr (.po/.mo)
seed_images/ # starter pictures used by `manage.py seed`
```

## ▶️ How to run
```
pip install -r requirements.txt
python manage.py migrate && python manage.py seed && python manage.py runserver
uvicorn config.asgi:application --port 8000   # like production: live updates (WebSockets) work; runserver falls back to polling
python manage.py test
python manage.py makemessages -l sw -l ar -l fr -l en && msgfmt --check (compile each .po)
```
- **Deploy:** the host runs `./build.sh` (`migrate`, `ensure_admin`, `restore_media`, `make_thumbs`; `seed` only when `SEED_ON_DEPLOY=True`, off by default since Jan 1, 2027 because every deploy put deleted demo data back). Anything the live site needs (plans, packages, templates, settings) goes in a data migration, not only in `seed_data.py`, because seed no longer runs on the Droplet; a fresh site runs `python manage.py seed` once by hand. On the Droplet `sakinah-deploy` pulls main, runs it with `/etc/sakinah/env` and restarts the `sakinah` service (uvicorn on 127.0.0.1:8000 behind nginx); `sakinah-autodeploy.timer` (every 2 min, `deploy/droplet/autodeploy.sh`) runs it by itself when main has a new commit (3 tries per commit, off with `touch /etc/sakinah/autodeploy-off`). Render uses `render.yaml`.

## 🔑 Environment variables
- **Django:**
  - `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SITE_URL`, `ADMIN_HOST`, `DJANGO_ADMIN_URL`
  - `HTTPS_ONLY`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`
- **Database and storage:**
  - `DATABASE_URL`, `DB_SSL`
  - `SUPABASE_PROJECT_REF`, `SUPABASE_BUCKET`, `SUPABASE_S3_KEY`, `SUPABASE_S3_SECRET`, `SUPABASE_REGION`
  - `MEDIA_ROOT`, `SERVE_MEDIA`, `WATERMARK_TEXT`
- **Admin:** `ADMIN_EMAIL`, `ADMIN_PASSWORD` (the first Super Admin)
- **Payments:** `PESAPAL_CONSUMER_KEY`, `PESAPAL_CONSUMER_SECRET`, `PESAPAL_SANDBOX`
- **Meta ads:** `META_PIXEL_ID`, `META_CAPI_TOKEN` (secret), `META_TEST_EVENT_CODE`, `META_CAPI_EXTRA_FIELDS`, `META_GRAPH_VERSION` (default v24.0)
- **Email:**
  - `BREVO_API_KEY` or `RESEND_API_KEY`
  - or `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`
  - `DEFAULT_FROM_EMAIL`
- **Calls:** `CLOUDFLARE_TURN_KEY_ID`, `CLOUDFLARE_TURN_API_TOKEN` (or `TURN_URLS`, `TURN_USERNAME`, `TURN_CREDENTIAL`)
- **Live updates and database pool:** `REDIS_URL` (optional; needed before running more than one server process), `DB_POOL_MAX` (default 8)
- **Hosting:** `PRODUCTION=True` (any host but Render: DEBUG off, HTTPS on, SECRET_KEY required). On the Droplet all settings live in `/etc/sakinah/env` (names: `deploy/droplet/env.example`).
- **Team alerts and limits:** `TEAM_ALERT_EMAIL` (default info@sakinah.co.tz, empty = off; new sign-ups, tickets and a summary of every Communication Center send), `DAILY_PEOPLE` (default 5, 0 = no limit)
- **Other:** `SITE_LANGUAGE`, `SEED_ON_DEPLOY` (default False: seed runs on deploy only when True), `WATERMARK_EXISTING`

## 🧭 Key decisions
- **Kiswahili is the default language (`SITE_LANGUAGE`, default "sw"; client's request, 29 Dec 2026), with four in total (en/sw/ar/fr).** Everyone sees Kiswahili until they pick another language; the choice is kept in a cookie and on the member's profile. Code texts stay English (`LANGUAGE_CODE` "en").
- **Starter database content is translated with `|tr`/`|trlines`, registered in `core/content_strings.py`.** Text the admin writes is shown exactly as written.
- **In the sw catalogue, an entry that matches the msgid keeps msgstr = msgid.** If it is empty, Django falls back to English.
- **Pesapal is embedded in an iframe on our own checkout page (`payments/pay/<invoice>/`).** The page follows the status itself.
- **"Upgrade Now" opens the pay page for that one plan (`/account/membership/?pay=<plan id>`, client's request): plan summary, months and total, no other packages; Pay with Pesapal then opens the checkout.** Close (or Back) returns to the packages.
- **Advertisers have separate accounts and login (`/advertise/`).** Members and advertisers must not mix.
- **Email verification is skipped if email cannot be sent.** That way nobody gets locked out; the error is shown in Communication.
- **"1 month" = 30 days (`days_per_month`).** Plans: Free, Bronze (Shaba in Kiswahili; was Basic until migration 0045) 30,000, Silver 50,000, Gold 70,000, Tanzanite 100,000 a month (plans are bought by the month only).
- **Advertising prices are the client's list (Dec 2026, migration 0042): advert packages Mikumi 20,000, Manyara 40,000, Ngorongoro 100,000, Serengeti 200,000 (30 days each; photos 1/3/5/10; website + WhatsApp link from Manyara; video link and Featured from Ngorongoro; Serengeti badge on Serengeti; it was called Gold until the client renamed it, migration 0044, slug `serengeti`, field still `gold_badge`), banners Top 250,000, Middle 150,000, Bottom 100,000 (30 days) and a one-week home banner 50,000 that takes turns in the Top spot.** Old packages and the sidebar/member-dashboard banner places are switched off, not deleted: running adverts and paid banners finish their time; an order on an old package picks a new one when it pays or renews. Package names show exactly as written (no translation).
- **Paid plans: unlimited messages; call minutes per week Bronze 60, Silver 120, Gold 240, Tanzanite unlimited (client's request, 29 Dec 2026: the plan stays monthly, the minutes come back every week).** Weeks count from `Member.calls_from` (the purchase; renewing keeps the same weeks), unused minutes do not carry over; when they run out only calls stop until the next week (`Member.calls_back_at`), with one notification a week.
- **Every new account gets a 3-day free trial (client's request, 29 Dec 2026; it was 7), counted from `profile_completed_at` (so filling in the profile does not use it up):** unlimited messages with up to 5 people it writes to first, 60 minutes of calls a day (only to people it is talking with). After it ends, a banner asks the member to choose a package; answering someone stays free. A member without a paid plan then gets 10 messages and 10 minutes of calls once, ever (`Member.FREE_MESSAGES`, `FREE_CALL_MINUTES`; client's request, 29 Dec 2026): the messages may start or continue a chat (`free_messages_used`, migration 0046; answers the reply rule allows don't use them), the minutes count from the trial's end and only to people they are talking with. The Free plan card shows both as the free trial.
- **Each advertiser's first advert is free for one month (`AdOrder.first_is_free`)**: it goes live without payment; later adverts and renewals are paid.
- **5 minutes without activity signs a person out**: `partials/idle.html` asks "Are you still there?" with a 60-second countdown; `IdleLogoutMiddleware` signs out after 7 quiet minutes (background polling does not count, a live call does).
- **Colours: Green (#00831e) leads, Magenta (#d0186b) supports, gold (#d4a62a) on every border, card and icon, white background.** Every text button (`.btn` and similar) is magenta with white text and a gold edge. Green menu bar, green "Anza safari" band, magenta footer; the hero photo frames, hero quote, Premium card and the Advertise hero stay magenta. The theme layer is the last section of `main.css`. Applies to public pages and the member area; the admin dashboard is unchanged.
- **Legal text is kept as translatable sections in `core/legal.py`, not in the database.** It changes rarely and must read the same in all four languages.
- **Tickets are followed through a private link (token), not a login.** Visitors without an account can still read and reply; anyone with the link can read the ticket.
- **The logo is the image `static/img/logo.png` (transparent background), shown by `partials/logo.html`; the green menu and the footer use `logo-outline.png` (white + gold outline that follows the logo shape, no white box).** A logo uploaded in Site Settings still overrides it.
- **Service categories no longer include Property & Land, Food & Restaurants, Vehicles, Electronics, Jobs or Health** (migration 0034 moves any adverts in them to Other Services).
- **The essentials are 90% of the profile meter and packages and payment buttons open at 92% (`members/data.py` ESSENTIAL_PCT, PACKAGES_PCT; client's request, 29 Dec 2026: essentials alone read 90-91% because languages are filled by default, education takes it to 92%); below it `/account/membership/` shows `membership_locked.html` (ring + what to add).** Essentials still unlock search, messages and calls.
- **Packages and prices are shown only inside the member area (client's request, Dec 2026).** Prices seen too early scare visitors away. `/premium/` sends visitors to signup and members to `/account/membership/`; the home Premium card shows no price to anyone, and the menu and footer hide the link from visitors.
- **Profile first, packages after (client's request).** Signup goes: form → verify email → guided set-up (`/account/profile/setup/`) → packages (`/account/membership/?welcome=1`, "Start my free trial"). Until the essentials are filled in (`members/data.py` COMPLETION rows marked essential: name/age/city/occupation from signup, profile photo, religion & values, about me, preferred age; together they are 90% of the profile meter, `ESSENTIAL_PCT`, so long forms do not tire people out), `ProfileGateMiddleware` blocks searching (`m_find`, `m_matches`, `matches`) and sending messages or calls; `Member.profile_completed_at` (migration 0037) records the moment, and once set it stays set.
- **Photo rules ask for "modest dress that reflects your religious values", not one religion's, and the Safety page, Safety Center, Community Guidelines and advertiser page speak of faith and religious values, not Islamic values (client's request, 29 Dec 2026).**
- **Members see only the other gender (client's request, 29 Dec 2026; `Member.same_gender`):** search, Find a Match, matches/likes/viewers lists, home featured and hero faces, conversations, and profile, like, shortlist, chat and call by address all leave out or refuse a same-gender account (404 for pages). Visitors without an account may still browse either gender; staff are not limited.
- **Partner preferences decide by default (client's request, 29 Dec 2026; `members/data.py` by_preference):** Find a Match and /matches/ use the member's preferred age range unless they pick another, and members in the preferred place (`pref_location`, matched on region) come first unless a place filter is chosen; suggestions too.
- **Religiosity (`Member.practice`) has "Recently baptised" (Amebatizwa karibuni, migration 0045) for Christians only:** the profile forms offer it only when the saved religion is Christian (`ProfileForm.__init__`), and the member search hides it for Muslims.
- **"Hide my eyes" covers only the eyes with a magenta masquerade mask edged in gold (`core/faces.py`), not the whole face.** Members stay recognisable as people but harder to identify; YuNet gives the eye positions. Photos hidden earlier keep their old blur.
- **Messages, read ticks, incoming calls and call set-up arrive live over one WebSocket per page (`static/js/live.js`).** The server sends a small nudge (`core/live_signals.py`, plus `members/calls.py` for `bulk_create`d call steps) and the page fetches through the normal views, so permissions and rendering stay in one place; polling stays as a slow backup. Measured locally: messages ~0.2 s, ringing ~0.15 s, call connected ~0.85 s after answering.
- **ASGI means no kept-open DB connections (`CONN_MAX_AGE=0`) and a psycopg 3 pool instead.** One uvicorn process on the free plan; the in-memory channel layer only works inside one process, so add Redis (`REDIS_URL`) before scaling out.
- **Members must be 18 or older (`core/forms.py` MIN_AGE):** signup and the profile refuse a lower age, and Settings refuses a date of birth under 18 or in the future.
- **The built-in Django admin (`DJANGO_ADMIN_URL`) is for Django superusers only; the client's Super Admin is staff + Owner group, so it gets a 404 there.** Anything the client needs is built into the dashboard instead.
- **Members outside Tanzania: a `Member.country` field (ISO code, default TZ, migration 0039) plus the existing `city` field as "the region" (`core/places.py`).** One field in the database; its label follows the country (Tanzania Mkoa with the 28-region list, Kenya County, US State, Oman Governorate, UAE Emirate, else Eneo) and outside Tanzania it is free text with an example hint (`static/js/places.js` switches the control). No street address, for members' safety. Our own country list in code, no new package. Profiles show "Nairobi, Kenya" (`Member.place`), cards in Tanzania show only the region (`place_short`). Search has a country filter (`filter_place`); adverts and events keep Tanzanian regions.
- **Locked profile details (anti-fraud, client's request): name, age, date of birth, gender, country, city, religion, marital status, occupation, education, phone and main photo (`core/profile_changes.py` LOCKED). Country and region are approved or rejected together (`PAIRED`).** Filling an empty one saves at once; changing or removing a filled one creates a `ProfileChange` (migration 0038) and the profile keeps the old value until staff approve it in Dashboard > Members > Profile Changes; the member gets a notification either way. Gallery photos, about me, interests and preferences stay free. Forms use `LockedFieldsMixin`.
- **In the profile wizard only the 90% (essential) steps are required (client's request).** They are what lets a member use the site; the optional steps can be skipped so long forms do not put people off.
- **A DigitalOcean Droplet in Frankfurt (2 GB), not App Platform (client's request to leave Render).** Selcom whitelists our server's IP and only a Droplet has a fixed outbound IP at no extra cost; Frankfurt sits next to Supabase eu-central-1; one uvicorn process because live updates have no Redis yet. Auto-deploy pulls from the Droplet (timer + read-only deploy key), not GitHub Actions or a webhook: no secret in GitHub, no new open port.
- **Nothing puts the cursor in a field by itself on a phone (client's request: the keyboard kept popping up).** Login/signup/password forms use `core.forms.NoAutofocus` (and `core.forms.PasswordChangeForm`); JS focuses only when `(pointer:coarse)` is false, and chat keeps the keyboard after Send only if it was already up.
- **On phones the search filters fold away behind their header (`/account/find/` green header, `/matches/` "Vichujio" button) with a count of active filters,** so the members found show near the top. Desktop is unchanged.
- **Verified members carry the client's "Verified Member" badge image (`static/img/verified-badge.webp` 256 px and `verified-badge-sm.webp` 64 px, transparent; `partials/vbadge.html`), not a green tick.** It sits on the photo of every card and profile and beside the name in chats, My Profile and Settings; who is verified is unchanged.
- **The Christian marriage guidelines (`/christian-marriage/`, footer "Explore") live in `core/christian_marriage.py` with English msgids and context "christian marriage"; the sw catalogue holds the client's own words unchanged, ar/fr are translations (client's request, Dec 2026).** The three photos are `static/img/christian-marriage/`. Terms item 6 is faith-neutral: heading "Respectful Communication and Values", conduct "aligned with your faith and values"; the Wali bullet stays (client's choice).
- **The three home-page banner places are big sliders (`{% banner_slider %}`, `partials/banner_slider.html`, slider JS at the end of `main.js`; client's request, Dec 2026): every live banner slides in turn, plus an "Advertise here" slide (links to `/advertise/#banners`) while the place has room; an empty place slides through three "Advertise here" slides in its own colours (top magenta, middle green, bottom dark gold).** Home pictures are 1200 × 300; desktops show the shorter 1200 × 300 space, phones keep the first, taller size (client's choices; a picture of another shape shows whole over a blurred copy). Sakinah's own "Tangaza Nasi" pictures (`HOUSE_ADS` in `core/templatetags/banners.py`, files in `static/img/house-ads/`, client's pictures Dec 2026) stand in for the "Advertise here" slides and open `/advertise/#banners`: top 2, middle 2, bottom 2 (the 2:1 burudani picture was taken out at the client's request, it looked small in the 4:1 space); the three Christmas/New Year 2027 ones end after 15 Jan 2027 (`until`). Paid banners come first; while a place still has room one of ours slides after them, and a full place shows only paid ones. They take no booking room. A place hidden in Banner Places shows nothing. Staff can put up a banner themselves (Dashboard > Banners > Add, `BannerStaffForm`): it goes live at once for the place's days. Sidebar/dashboard places still use `{% banner %}`.
- **Every sign-in emails the account owner (client's request, Dec 2026; `core/login_alert.py` `LoginAlertMixin` on the member, advertiser and admin login views): time (EAT), IP (last X-Forwarded-For entry, which nginx adds), device ("Chrome on Android"), a "Change my password" button, in the owner's language.** A browser that signed in to the same account in the last 12 hours (signed cookie `sk_known`) gets no repeat, because the 7-minute idle sign-out would flood inboxes; the mail goes on a background thread and a mail error never blocks the sign-in. No location (would need an outside service).
- **Meta ads measurement (client's request, Dec 2026): conversions go server to server through the Conversions API (`core/meta_capi.py`), the browser Pixel (`partials/meta_pixel.html`) sends only PageView on public pages.** CompleteRegistration on member and advertiser signup, Purchase (TZS, `pay-<invoice>`) once Pesapal confirms (`pesapal.complete`); the payer's IP/browser are kept at checkout because the IPN comes from Pesapal. Email, phone, names, city, country and account id are SHA-256 hashed; gender and birth date only with `META_CAPI_EXTRA_FIELDS=True` (sensitive on a marriage site, client decides). Sent after commit on a thread, 5 s timeout, errors only logged; off until `META_PIXEL_ID` + `META_CAPI_TOKEN` are set. Private member pages (messages, profiles, likes, notifications, edit profile, member area, dashboard) carry no Pixel. `ClickIdMiddleware` keeps `?fbclid=` in the `_fbc` cookie.
- **The admin dashboard is on its own subdomain (`ADMIN_HOST`, `AdminHostMiddleware`).** This keeps it away from the public site.
- **"Delete my account" waits 30 days (client's request; `members/leaving.py`, migration 0043): `Member.status = "deleting"` + `delete_after`, signed out everywhere, an email with the day; hidden from every member at once (status is not "active", plus likes, chats, counts, views and activity skip it).** Signing in again does not cancel it by itself: `LeavingAccountMiddleware` shows only `/account/deleting/` with a "Keep my account" button (a suspended account stays suspended). `manage.py purge_deleted_accounts` removes the expired ones daily (systemd `sakinah-purge.timer`, 03:00, `deploy/droplet/timers.sh`).

- **The team inbox hears about every sign-up and ticket at once (client's request, 31 Dec 2026; `core/team_alert.py`): member and advertiser sign-ups, every new `SupportTicket` (any page, via post_save) and every reply the person sends on one go to `TEAM_ALERT_EMAIL` in Kiswahili as a branded HTML mail (`templates/emails/team_alert.html`, plain-text copy) with a dashboard button; links always carry the full address (an empty `SITE_URL=` now falls back to https://www.sakinah.co.tz).** Staff answers reach info@ once, as a "Nakala ya jibu" copy (`team_alert.staff_answer`, called from `core/support.answered`, with who answered); post_save skips staff replies so one answer is never two mails. Mail goes after commit on a thread and never blocks the person.
- **A member discovers only 5 new people a day (client's request, 31 Dec 2026; `members/daily.py`, `DailyPick`, migration 0047; no note about it on the search pages, client's request): random, the same all day, never someone shown on an earlier day (a new round once everyone was shown); partner age first, then preferred region.** Find a Match, `/matches/`, dashboard suggestions and the home page show only today's people; other profiles show `daily_limit.html`, and like/shortlist/message are refused. People already in touch stay open (likes either way, shortlist, messages, blocks, people who viewed me). Staff and advertisers are not limited; `DAILY_PEOPLE` sets the number. Visitors (not signed in) see 20 random people on the home page (`HOME_PEOPLE`, a new draw each visit, photos first; the featured flag no longer picks them).

- **`seed` no longer runs on deploy (client's request, 1 Jan 2027; `SEED_ON_DEPLOY` defaults to False in `build.sh`).** It used `get_or_create`, so every deploy put back demo members, events, vendors and articles that had been deleted. Existing plans, packages and settings stay as they are in the database; new required content needs a data migration.

## 📐 Conventions
- **Naming:**
  - Python snake_case.
  - Short CSS class names per page (`.hm-*` honeymoon, `.adc` advert card, `.msb` member sidebar).
- **Code:**
  - Server-rendered Django, with no JS framework.
  - Every UI string goes through `{% translate %}`/`_()`. JS strings go in `core/js_strings.py`.
- **UI language:** Kiswahili first, then translations in en/ar/fr (Arabic is RTL).
- **Git workflow:**
  - Work on a branch (`claude/...`), then a PR to main.
  - Merge only when the user says "merge".
- **Avoid:**
  - Secrets in code or chat.
  - Force-push.
  - Editing old migrations; write a new one.

## ✅ Current state
**Done:**
- Member profiles, matching, messages, voice/video calls (call minutes per plan), likes, events, articles.
- Membership plans with Pesapal; one-tap checkout with Pesapal inside our page.
- Advertisers: own accounts, advert packages (Mikumi/Manyara/Ngorongoro/Serengeti: up to 10 photos, video link, website/WhatsApp buttons, Featured/Serengeti badges), home page banners (Top, Middle, Bottom, one week). Video is a link (YouTube plays on the page); no video upload.
- Honeymoon destinations/packages, Services with a dropdown, Post Ad in the menu.
- Email verification (code and link), Communication Center with a "Send test email" button.
- Four languages, including all starter content. The site tagline is "Pata Mwenza, Pata Utulivu" (migration 0035), translated through `|tr`.
- Colours: green leads, magenta supports, gold framing; new image logo on the public site and in the member area.
- Help Centre `/support/` (`core/views_support.py`, `core/support.py`, `templates/support/`):
  - Anyone can open a ticket, with or without an account. A visitor gives an email or a phone number; members and advertisers are recognised automatically.
  - Each ticket gets a number (TKT-00001) and a private link (`/support/t/<token>/`).
  - Replies go back and forth in a conversation; statuses are New, In progress, Answered and Closed.
  - The admin answers in Support Tickets, and the person gets an email and/or a notification. The answer email is branded HTML like the info@ alerts (`templates/emails/ticket_answer.html`, green header, answer box, "See the ticket and reply" button, plain-text copy), in the member's chosen language (guests: the site language), with the ticket link on the public address. The "ticket received" email (`support.opened`) is still plain text.
  - A floating "Need help?" button shows on every public page, and the home page has a help section.
  - Spam: a hidden honeypot field and a limit of 5 tickets per IP per hour.
- Live chat on both message pages (`/messages/` and `/account/messages/`): sent bubbles show at once, new messages and read ticks arrive by themselves, no duplicates (bubbles carry `data-id`).
- Form errors are red and obvious: a red summary box at the top of signup ("Your account was not created yet"), red fields with an icon and message under each, and the page scrolls to the first mistake (`partials/field.html`, end of `main.css`/`main.js`). Django's password/required messages are translated (`core/django_strings.py` FORM_ERRORS).
- Accounts without a profile (a broken half-way sign-up) show in a yellow box when staff search Members Management, with a Delete button that frees the email (`dashboard/views.py` `orphan_accounts`). Member and advertiser sign-ups save the account and profile in one transaction, so new ones cannot appear.
- Guided profile set-up (`members/setup.py` STEPS, `members/templates/members/setup.html`, `/account/profile/setup/<step>/`): 8 steps. The 4 required ones (`S.REQUIRED`: photo, religion & values, about me, partner age = 90%) come first, in order, and cannot be skipped. The 4 optional ones (education & work = 92% and packages open, lifestyle, family, 3 more photos) open after them, are marked "Optional" and have a Skip button; skipped steps are kept in the session, and "Complete my profile" later goes back to them. The page has a live ring and bar (the % climbs while typing, from the meter weights in `S.live`), 90%/92% flags, a minutes-left countdown, a locked stepper, and toasts and confetti at the milestones. `static/js/wizard.js` sends Next/Skip/Back/uploads with fetch (`X-Wizard`); the view answers with the next step's page in the same request (`X-Wz-Url`, or `X-Wz-Go` for the end page) and only `main` is swapped: one round trip, ~25 ms server time. Photos over 700 KB are shrunk to 1600 px in the browser first. The hint names the field holding Next back, and "About me" shows a 40-character counter. Signup, email verification, the profile gate and every "Complete my profile" button lead there; Edit Profile still shows everything at once.
- Profile changes: members see what is waiting (`members/_pending.html` on Edit Profile, Photos and Settings) with a 🔒/⏳ note under each locked field and an optional reason; staff approve or reject (with a reason) in `dashboard/profile_changes.html`, counted in the sidebar badge.
- Photos: members can choose a file or take one with the camera (`static/js/camera.js`: full-screen on phones, face guide, 3/10 s timer, flash, and every button sinks, glows and buzzes when pressed; front camera first, can switch to the back one), on the Photos page and in Settings.
- Info pages, all in four languages and linked from the footer: About (`/about/`), Terms (`/terms/`), Privacy Policy (`/privacy/`), Privacy Policy for Advertisers (`/advertise/privacy/`, also linked from the advertiser sign-up form) and Safety Center (`/safety/`). Their text lives in `core/legal.py`; Terms, both privacy policies and Safety share `templates/legal/page.html`, and their styles are in `static/css/legal.css`.

- Verification: `/account/profile/verification/` has a clear form (`members/forms.py` VerificationForm: type of ID, photo or PDF up to 10 MB, optional note) that saves a verification ticket; unverified members see a "Get the Verified Member badge" card (`members/_verify_cta.html`) on the Dashboard and My Profile, the home hero's "Verified" card shows the badge with a soft gold glow and a "Get verified →" line ("View your request" while one is open) and leads to the request page (`core/views.py` home_verify: visitors log in first; verified members, staff and advertisers see the badge with no link; client's request, it replaced the old band after Featured matches), and the profile tabs scroll the open tab into view on phones. Staff approve in Support Tickets ("Verify … when I save") or Members ("Approve & verify").
- Home page ad spaces: three big sliding banner places with our own "Tangaza Nasi" pictures (or "Advertise here" slides) when free, and staff can add a banner straight from the dashboard.
- Account deletion with 30 days' grace: hidden at once, email + on-screen day, keep-my-account page, daily purge timer on the Droplet.
- Meta Pixel (PageView, public pages) and Conversions API (CompleteRegistration, Purchase); off until the env settings are filled in.
- Sign-in alert emails (time, IP, device) for members, advertisers and staff, four languages.
- New Year 2027 greeting on the home page (`static/js/newyear.js`, loaded through `partials/newyear.html` on home, login and signup only from 1 to 7 Jan 2027 EAT): fireworks + four-language message, once per browser session, closes by itself after 8 s; remove after Jan 7.
- Communication Center can target members by profile photo and by language (`dashboard/views.py` `recipients`; quick button "No profile photo"), and `{name}` works in the subject too. Seeded templates "Photo Reminder (Kiswahili)" and "Photo Reminder (English)" remind members without a photo why it matters (no religious wording, for every member whatever their signup date). Every send also mails one copy to the team inbox (`TEAM_ALERT_EMAIL`) as a branded Kiswahili HTML mail (`core/team_alert.broadcast_copy`, `templates/emails/broadcast_copy.html`, plain-text copy; client's request, 1 Jan 2027): count and channel tiles, audience, who sent it, time, the whole message with `{name}` shown as a [jina] chip, a numbered list of who got it (name, email, signup date; 100 in HTML then "na wengine N", 500 in the text copy) and a button to the Communication Center on the admin address. Emails to members are branded HTML too (`dashboard/views.send_member_mails`, `templates/emails/broadcast.html`: green header, subject as heading, the message in a box exactly as written with {name} filled in, "Open Sakinah" button, plain-text copy); the words around the message are in the member's own language.
- Country and region for members anywhere: signup, Edit Profile, Settings and the dashboard ask the country, then the region under its local name; search, matches and the dashboard filter by country; CSV export/import carry the country.

**In progress:**
- Nothing right now.

## 🐛 Known bugs
- No known bugs right now. Live Pesapal and Brevo have not been tested here, because the network blocks those sites.

## 🎯 Next steps (by priority)
1. Move to the DigitalOcean Droplet following `DEPLOY-DROPLET.md` (create it, setup.sh, fill `/etc/sakinah/env`, test on `new.sakinah.co.tz`, give Selcom the Droplet IP, move DNS, then suspend Render).
2. Confirm live payments and Brevo email (the "Send test email" button) after deploy; verification and password-reset emails need `BREVO_API_KEY` and a sender verified in Brevo.
3. Refund Policy page for Pesapal approval (same template as Terms/Privacy).
4. Social media links in the footer (Facebook, Instagram, YouTube, WhatsApp) still point to `#`.

Last updated: 2027-01-01.
