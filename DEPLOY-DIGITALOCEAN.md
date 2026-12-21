# Kuhamisha Sakinah kwenda DigitalOcean (App Platform)

Seva ya app inahamia DigitalOcean, lakini **database na picha zinabaki Supabase**, kwa hiyo hakuna data inayohamishwa.
Mpangilio uko kwenye `.do/app.yaml`, na majina ya environment variables yako kwenye `.do/env.template`.

Mpangilio wa kazi:
1. Tunaweka site mpya DigitalOcean.
2. Tunaijaribu kwenye anwani ya muda (`xxxx.ondigitalocean.app`).
3. Tunahamisha domain.
4. Tunazima Render.

Kwa njia hii site haizimiki hata dakika moja.

> ⚠️ Usibandike password, API key wala `DATABASE_URL` kwenye chat. Ziweke moja kwa moja kwenye dashboard ya DigitalOcean.

---

## Hatua 0: Kabla ya kuanza

**a) Ruhusa yako kwenye team.** Ukiwa na role ya **Modifier**, inawezekana uweze kubadilisha resources zilizopo tu lakini usiweze kuunda mpya.
- Ukibonyeza **Create → App Platform** na ukapata "permission denied", au kitufe hakifanyi kazi, mwombe mmiliki (Owner) akubadilishie role iwe **Member**.
- Njia nyingine ni yeye mwenyewe aunde app kwa hatua ya 2, kisha wewe uendelee na hatua zinazofuata.

**b) Region ya Supabase.** Supabase → Project Settings → General → **Region**.
- Kama ni *Central EU (Frankfurt)* (`eu-central-1`), tumia DigitalOcean **Frankfurt (FRA1)**.
- Kama ni nyingine, chagua region ya DigitalOcean iliyo karibu nayo. Seva na database zikiwa mbali, kila ukurasa unachelewa.

**c) Nakili environment variables za Render.** Render → service `sakinah` → **Environment**. Fungua `.do/env.template` kwenye repo, kisha jaza kila thamani kutoka Render kwenye notepad ya kompyuta yako (si kwenye chat).
- Tumia **`SECRET_KEY` ile ile ya Render**, ili watu walioingia wasitolewe nje.

**d) Gharama.** Instance ya 1 GB ni takriban **$12 kwa mwezi** (hakiki bei kwenye ukurasa wa DigitalOcean). Usichague 512 MB, kwa sababu OpenCV (kuficha macho) inahitaji RAM zaidi.

---

## Hatua 1: Unda App

1. https://cloud.digitalocean.com → hakikisha juu kushoto umechagua **team ya mteja**, si account yako binafsi.
2. **Create → App Platform**.
3. **Source: GitHub**.
   - Mara ya kwanza utaombwa kuunganisha GitHub. Ruhusu *DigitalOcean* ifikie repo `Barackwilliam/sakinah` (unaweza kuchagua "Only select repositories" na kuchagua hiyo tu).
4. **Repository:** `Barackwilliam/sakinah`, **Branch:** `main`, weka tiki ✅ **Autodeploy**. Kisha **Next**.

## Hatua 2: Mpangilio wa service (Resources)

DigitalOcean itagundua kuwa ni Python. Bonyeza **Edit** kwenye web service, kisha weka:

| Sehemu | Thamani |
|---|---|
| Resource type | **Web Service** |
| Build command | `./build.sh` |
| Run command | `uvicorn config.asgi:application --host 0.0.0.0 --port 8080 --proxy-headers --forwarded-allow-ips "*" --ws-ping-interval 20 --timeout-keep-alive 30` |
| HTTP port | `8080` |
| Instance size | **1 GB RAM / 1 vCPU** (Basic) |
| Containers | **1** (usiongeze, kwa sababu live updates zinahitaji process moja bila Redis) |
| Health check | **TCP** (si HTTP), port 8080 |

## Hatua 3: Environment variables

Nenda **Environment Variables → App-level → Edit → Bulk Editor**.

1. Bandika mistari hii kwanza:
   ```
   PRODUCTION=True
   DEBUG=False
   APP_DOMAIN=${APP_DOMAIN}
   SUPABASE_BUCKET=nusrah-media
   WATERMARK_TEXT=sakinah.co.tz
   ```
2. Chini yake bandika zile ulizojaza kwenye notepad (Hatua 0c).
3. Bonyeza **Save**.
4. Kwa kila siri, weka tiki **Encrypt**: `SECRET_KEY`, `DATABASE_URL`, `SUPABASE_S3_KEY`, `SUPABASE_S3_SECRET`, `ADMIN_PASSWORD`, `BREVO_API_KEY`, `PESAPAL_CONSUMER_KEY`, `PESAPAL_CONSUMER_SECRET`, `CLOUDFLARE_TURN_API_TOKEN` na `DJANGO_ADMIN_URL`.
5. **Scope** ya kila variable iwe **Run and build time**. Build inahitaji `SECRET_KEY` na `DATABASE_URL`, kwa sababu inaendesha `migrate`.

Kuhusu `ADMIN_HOST` na `SITE_URL`: ziweke kama zilivyo Render. Kama Render hazipo, ziache tupu.

## Hatua 4: Jina, region na kuunda

1. **App name:** `sakinah`.
2. **Region:** **Frankfurt**, au ile uliyochagua kwenye Hatua 0b.
3. **Create Resources**.

Build inachukua takriban dakika 5–10. Fuatilia kwenye **Activity → Build logs**. Mwishoni utaona `Uvicorn running on http://0.0.0.0:8080`.

## Hatua 5: Jaribu kwenye anwani ya muda

Fungua anwani `https://sakinah-xxxxx.ondigitalocean.app` (iko juu kwenye ukurasa wa app), kisha jaribu haya:

- [ ] Ukurasa wa nyumbani unafunguka, picha zinaonekana (zinatoka Supabase).
- [ ] Kuingia (login) kwa akaunti ya member iliyopo.
- [ ] Usajili mpya → email ya code inafika → wizard ya profile → kupakia picha / kupiga picha.
- [ ] Ujumbe unafika papo hapo (fungua browser mbili kwa akaunti mbili).
- [ ] Simu ya sauti au video inaunganika.
- [ ] Dashboard ya admin: `/dashboard/login/` → **Mawasiliano → Tuma email ya majaribio**.

Kwa sasa Render na DigitalOcean zote zinatumia database moja, na hilo ni salama. Malipo ya Pesapal yajaribu **baada** ya kuhamisha domain (Hatua 6).

## Hatua 6: Hamisha domain

Kwanza fahamu DNS ya `sakinah.co.tz` inasimamiwa wapi: kwa msajili wa domain, Cloudflare, au kwingineko.

1. DigitalOcean → app → **Settings → Domains → Add Domain**. Ongeza `www.sakinah.co.tz`, kisha `sakinah.co.tz`, na `admin.sakinah.co.tz` kama inatumika. DigitalOcean itakuonyesha records za kuweka.
2. Kwenye DNS yako badilisha records:
   - `www` → **CNAME** → `sakinah-xxxxx.ondigitalocean.app`
   - `admin` → **CNAME** → `sakinah-xxxxx.ondigitalocean.app`
   - `@` (sakinah.co.tz bila www): kama DNS yako ina **ALIAS/ANAME** au "CNAME flattening" (Cloudflare ina hii), ielekeze kwenye anwani hiyo hiyo. Kama haina, weka **URL forwarding/redirect** ya `sakinah.co.tz` → `https://www.sakinah.co.tz`.
   - Njia mbadala: hamishia nameservers kwa DigitalOcean (`ns1/ns2/ns3.digitalocean.com`) na DigitalOcean itasimamia kila kitu, pamoja na `@`. Ukichagua hii, hakikisha kwanza umenakili records nyingine zote, hasa za email (MX, TXT/SPF, DKIM za Brevo), ziingie DigitalOcean. La sivyo email zitaacha kufanya kazi.
3. Subiri DNS ibadilike (dakika chache hadi saa kadhaa) na cheti cha SSL kiwe **Active** kwenye DigitalOcean → Domains.
4. Fungua `https://www.sakinah.co.tz`, kisha **sasa jaribu malipo ya Pesapal** (kiasi kidogo). Anwani ya IPN inajisajili upya yenyewe.

## Hatua 7: Zima Render

Baada ya siku 1–2 bila matatizo:
- Render → service → **Settings → Suspend**. Usiifute bado; iache wiki moja kama akiba.
- Baadaye unaweza kuifuta, na pia kuondoa domain kwenye Render.

Kuanzia hapo, kila `merge` kwenda `main` inadeploy DigitalOcean yenyewe.

---

## Matatizo ya kawaida

| Dalili | Sababu na suluhisho |
|---|---|
| Build inashindwa: "Set the SECRET_KEY environment variable" | `SECRET_KEY` haipo, au scope yake si **Run and build time** |
| Build inashindwa kwenye `migrate` | `DATABASE_URL` si sahihi, au scope si build time. Tumia URI ya Supabase **Session pooler** |
| "Bad Request (400)" | Domain haipo kwenye `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` |
| Deploy inakwama kwenye health check | Port si `8080`, au health check ni HTTP badala ya **TCP** |
| "Out of memory" / container inajirestart | Instance ni ndogo; tumia 1 GB au 2 GB |
| Picha hazionekani | `SUPABASE_*` hazijawekwa sawa |
| Ujumbe haufiki papo hapo | Containers ziko zaidi ya 1. Rudisha kuwa 1 |
