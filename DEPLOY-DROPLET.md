# Kuhamisha Sakinah kwenda DigitalOcean Droplet

Droplet ni seva yetu wenyewe yenye **IP ya kudumu**. IP hiyo ndiyo tunawapa Selcom ili waiweke kwenye whitelist.
**Database na picha zinabaki Supabase**, kwa hiyo hakuna data inayohamishwa.

Scripts ziko kwenye `deploy/droplet/`:
- `setup.sh`: inaandaa seva mara moja (nginx, Python, firewall, service).
- `deploy.sh`: inaweka toleo jipya la site. Kwenye seva inaitwa kwa command `sakinah-deploy`.
- `env.example`: majina ya settings za kujaza.

Mpangilio wa kazi:
1. Seva mpya.
2. Tunaijaribu kwenye `new.sakinah.co.tz`.
3. Tunahamisha domain.
4. Tunazima Render.

Site haizimiki hata dakika moja.

> ⚠️ Usibandike password, API key wala `DATABASE_URL` kwenye chat. Zinaandikwa moja kwa moja kwenye seva tu.

---

## Hatua 1: Unda Droplet

Kwenye project ya mteja **Sakina**: **Create → Droplets**, kisha:

| Sehemu | Chagua |
|---|---|
| Region | **Frankfurt (FRA1)**, karibu na Supabase |
| Image | **Ubuntu 24.04 (LTS) x64** |
| Size | **Basic → Regular → 2 GB RAM / 1 CPU** |
| Authentication | **Password**: tengeneza password ndefu na uihifadhi mahali salama, si kwenye chat |
| Monitoring | ✅ (bure) |
| Hostname | `sakinah` |
| Project | **Sakina** |

Bonyeza **Create Droplet**. Baada ya dakika 1, Droplet itaonekana pamoja na **ipv4** yake (mfano `164.90.x.x`). **Hiyo ndiyo IP ya Selcom.**

## Hatua 2: Fungua console ya seva

Droplet → **Access** → **Launch Droplet Console** (kama `root`). Itafunguka dirisha jeusi la kuandika commands.

> Kubandika kwenye console: **Ctrl+Shift+V** au right-click → Paste.

## Hatua 3: Mtumiaji na ufunguo wa GitHub

Bandika hizi zote kwa pamoja:

```bash
adduser --disabled-password --gecos "" sakinah
runuser -u sakinah -- ssh-keygen -t ed25519 -N "" -f /home/sakinah/.ssh/id_ed25519 -C sakinah-droplet
ssh-keyscan github.com >> /home/sakinah/.ssh/known_hosts 2>/dev/null; chown sakinah: /home/sakinah/.ssh/known_hosts
cat /home/sakinah/.ssh/id_ed25519.pub
```

Mstari wa mwisho utaonyesha ufunguo unaoanza na `ssh-ed25519 ...`. Huu ni ufunguo wa umma, si siri. Kisha:
- GitHub → repo `sakinah` → **Settings → Deploy keys → Add deploy key**.
- Title: `droplet`. Bandika ufunguo. **Usiweke** tiki ya "Allow write access". **Add key**.

## Hatua 4: Pakua code na uandae seva

```bash
runuser -u sakinah -- git clone git@github.com:Barackwilliam/sakinah.git /home/sakinah/app
bash /home/sakinah/app/deploy/droplet/setup.sh new.sakinah.co.tz,sakinah.co.tz,www.sakinah.co.tz,admin.sakinah.co.tz
```

Inachukua takriban dakika 5–10. Mwishoni utaona **Done. Next:** pamoja na **Outbound IP for Selcom**.

## Hatua 5: Jaza settings

```bash
nano /etc/sakinah/env
```

1. Jaza thamani kutoka Render (Render → service `sakinah` → **Environment**). Tumia **`SECRET_KEY` ile ile ya Render**, ili watu walioingia wasitolewe nje.
2. Kanuni: mstari mmoja = `JINA=thamani`, **bila alama za nukuu (" ")**.
3. Kuhifadhi: **Ctrl+O**, kisha **Enter**, kisha **Ctrl+X**.

## Hatua 6: Washa site

```bash
sakinah-deploy
```

Mwishoni utaona `==> Site is up (200)`. Ikishindwa, angalia sababu kwa:

```bash
journalctl -u sakinah -n 50 --no-pager
```

## Hatua 7: Anwani ya majaribio + HTTPS

1. Kwa anayesimamia DNS ya `sakinah.co.tz`, ongeza record: **A**, jina `new`, thamani = **IP ya Droplet**.
2. Baada ya dakika chache, kwenye console:
   ```bash
   certbot --nginx -d new.sakinah.co.tz
   ```
   Itauliza email (kwa taarifa za cheti) na kukubali masharti.
3. Fungua `https://new.sakinah.co.tz` na ujaribu haya:
   - [ ] Ukurasa wa nyumbani na picha
   - [ ] Login
   - [ ] Usajili mpya → email ya code → wizard → kupakia picha
   - [ ] Ujumbe unafika papo hapo
   - [ ] Simu ya sauti au video
   - [ ] Dashboard → Mawasiliano → Tuma email ya majaribio

## Hatua 8: Wape Selcom IP

Wape **IP ya Droplet** (ipv4 kutoka Hatua 1). Maombi yote yanayotoka kwenye site yanatumia IP hiyo.
**Usiifute (Destroy) Droplet.** Ukiunda mpya, IP itabadilika.

## Hatua 9: Hamisha domain

1. Kwenye DNS badilisha records ziende **IP ya Droplet**:
   - **A** `@` (sakinah.co.tz)
   - **A** `www`
   - **A** `admin`, kama inatumika
   - Futa CNAME za zamani za Render kama zipo.
   - **Usiguse** records za email (MX, TXT).
2. Subiri DNS ibadilike (dakika hadi saa chache), kisha:
   ```bash
   certbot --nginx -d sakinah.co.tz -d www.sakinah.co.tz -d admin.sakinah.co.tz
   ```
3. Jaribu `https://www.sakinah.co.tz`, kisha jaribu **malipo ya Pesapal** (kiasi kidogo).
4. Baada ya siku 1–2 bila matatizo: Render → service → **Settings → Suspend**. Usiifute kwa wiki moja.

---

## Kila toleo jipya (baada ya `merge`)

Inajiweka yenyewe. Kila dakika 2 seva inaangalia `main` kwenye GitHub (kwa deploy key ile ile, ya kusoma tu). Ukiunganisha PR, ndani ya dakika 2 hadi 5 inaendesha `sakinah-deploy` yenyewe. Hakuna siri kwenye GitHub wala port mpya.

Deploy ikishindwa, inajaribu mara 3 tu, kisha inasubiri commit mpya (au uiendeshe mwenyewe). Bado unaweza kuendesha deploy mwenyewe kwenye console wakati wowote:
```bash
sakinah-deploy
```

| Unataka | Command |
|---|---|
| Kuona deploy za moja kwa moja | `journalctl -u sakinah-autodeploy -n 50 --no-pager` |
| Kuzima deploy ya moja kwa moja | `touch /etc/sakinah/autodeploy-off` |
| Kuiwasha tena | `rm /etc/sakinah/autodeploy-off` |
| Muda wa ukaguzi ujao | `systemctl list-timers sakinah-autodeploy.timer` |

## Commands za msaada

| Unataka | Command |
|---|---|
| Kuona makosa ya site | `journalctl -u sakinah -n 50 --no-pager` |
| Kuwasha upya site | `systemctl restart sakinah` |
| Hali ya site | `systemctl status sakinah` |
| Kukagua nginx | `nginx -t` |
| Kubadilisha settings | `nano /etc/sakinah/env`, kisha `systemctl restart sakinah` |
| IP ya seva | `curl -4 ifconfig.me` |

Vyeti vya HTTPS vinajirenew vyenyewe (certbot timer). Updates za usalama za Ubuntu zinawekwa zenyewe (unattended-upgrades).
