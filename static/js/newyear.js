/* New Year 2027 greeting: fireworks and a short message over the home, login and signup pages, once per browser session.
   The template only loads this file from 1 to 7 January 2027 (Dar es Salaam time); the check below is a backup, so a page
   that was left open stops showing it once the week is over. No library: one canvas and a little CSS. */
(function () {
  var END = Date.UTC(2027, 0, 7, 21, 0, 0);            // 8 Jan 2027 00:00 EAT
  if (Date.now() >= END) return;
  var KEY = "sk-newyear-2027";
  try { if (sessionStorage.getItem(KEY)) return; sessionStorage.setItem(KEY, "1"); } catch (e) {}

  var T = {
    sw: { t: "Heri ya Mwaka Mpya", p: "Sakinah inakutakia mwaka wa baraka, amani na upendo.", b: "Karibu", c: "Funga" },
    en: { t: "Happy New Year", p: "Sakinah wishes you a year of blessings, peace and love.", b: "Continue", c: "Close" },
    ar: { t: "سنة جديدة سعيدة", p: "تتمنى لكم سكينة عامًا مليئًا بالبركة والسلام والمحبة.", b: "متابعة", c: "إغلاق" },
    fr: { t: "Bonne année", p: "Sakinah vous souhaite une année de bénédictions, de paix et d'amour.", b: "Continuer", c: "Fermer" }
  };
  var lang = (document.documentElement.lang || "sw").slice(0, 2), s = T[lang] || T.sw;
  var still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  var css = document.createElement("style");
  css.textContent =
    ".ny{position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;padding:20px;box-sizing:border-box;background:radial-gradient(ellipse at center,rgba(0,40,14,.84),rgba(0,14,5,.94));opacity:0;transition:opacity .5s ease}" +
    ".ny.on{opacity:1}.ny canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}" +
    ".ny-card{position:relative;box-sizing:border-box;width:min(420px,100%);text-align:center;padding:30px 26px 26px;border-radius:24px;background:linear-gradient(160deg,#ffffff,#f2fdf5);" +
    "border:2px solid #d4a62a;box-shadow:0 0 0 6px rgba(212,166,42,.18),0 30px 70px rgba(0,0,0,.45);transform:scale(.9) translateY(14px);transition:transform .6s cubic-bezier(.2,.9,.3,1.3)}" +
    ".ny.on .ny-card{transform:none}" +
    ".ny-x{position:absolute;top:10px;inset-inline-end:10px;width:36px;height:36px;border:0;border-radius:50%;background:#f1f1f1;color:#333;font:400 24px/36px system-ui,sans-serif;cursor:pointer}" +
    ".ny-x:hover{background:#e4e4e4}" +
    ".ny-k{display:block;color:#d81b60;font:700 12px/1 'Plus Jakarta Sans',system-ui,sans-serif;letter-spacing:.18em;text-transform:uppercase}" +
    ".ny-t{margin:12px 0 0;color:#006f1a;font:700 30px/1.15 'Playfair Display',Georgia,serif}" +
    ".ny-y{display:block;margin:4px 0 8px;font:800 72px/1 'Playfair Display',Georgia,serif;background:linear-gradient(90deg,#b8860b,#f3cc6b,#d4a62a);" +
    "-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:#d4a62a}" +
    ".ny-p{margin:0 0 20px;color:#3b3f48;font:500 15.5px/1.5 'Plus Jakarta Sans',system-ui,sans-serif}" +
    ".ny-b{border:0;border-radius:999px;padding:13px 34px;background:linear-gradient(135deg,#e0217a,#b8104f);color:#fff;font:700 15px/1 'Plus Jakarta Sans',system-ui,sans-serif;" +
    "cursor:pointer;box-shadow:0 10px 22px rgba(216,27,96,.35)}.ny-b:hover{filter:brightness(1.08)}" +
    "@media(max-width:480px){.ny-t{font-size:25px}.ny-y{font-size:60px}.ny-card{padding:26px 20px 22px}}";
  document.head.appendChild(css);

  var box = document.createElement("div");
  box.className = "ny"; box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", s.t + " 2027");
  box.innerHTML = '<canvas></canvas><div class="ny-card"><button type="button" class="ny-x"></button>' +
    '<span class="ny-k">&#10022; Sakinah &#10022;</span><h2 class="ny-t"></h2><span class="ny-y">2027</span><p class="ny-p"></p>' +
    '<button type="button" class="ny-b"></button></div>';
  box.querySelector(".ny-x").setAttribute("aria-label", s.c); box.querySelector(".ny-x").textContent = "\u00d7";
  box.querySelector(".ny-t").textContent = s.t;
  box.querySelector(".ny-p").textContent = s.p;
  box.querySelector(".ny-b").textContent = s.b;
  document.body.appendChild(box);
  requestAnimationFrame(function () { box.classList.add("on"); });

  var done = false, raf = 0, timer, before = document.activeElement;
  function close() {
    if (done) return; done = true; clearTimeout(timer);
    box.classList.remove("on");
    setTimeout(function () { cancelAnimationFrame(raf); box.remove(); css.remove(); }, 550);
    document.removeEventListener("keydown", onKey);
    if (before && before.focus && document.contains(before)) before.focus({ preventScroll: true });   // back to the form field the visitor was in
  }
  function onKey(e) { if (e.key === "Escape") close(); }
  box.querySelector(".ny-x").onclick = close; box.querySelector(".ny-b").onclick = close;
  box.addEventListener("click", function (e) { if (e.target === box) close(); });
  document.addEventListener("keydown", onKey);
  timer = setTimeout(close, 8000);                      // goes away by itself; the page is never blocked for long
  box.querySelector(".ny-b").focus({ preventScroll: true });

  if (still) return;                                    // reduced motion: the message without the fireworks

  var cv = box.querySelector("canvas"), cx = cv.getContext("2d"), W, H, dpr = Math.min(window.devicePixelRatio || 1, 2);
  function size() { W = innerWidth; H = innerHeight; cv.width = W * dpr; cv.height = H * dpr; cx.setTransform(dpr, 0, 0, dpr, 0, 0); }
  size(); addEventListener("resize", size);
  var COLORS = ["#f3cc6b", "#d4a62a", "#ff4f9a", "#e0217a", "#3ddc6b", "#ffffff", "#ffd36e"];
  var small = W < 600, MAX = small ? 380 : 900;
  var rockets = [], sparks = [], last = 0, next = 0;
  function launch() {
    var x = W * (0.12 + Math.random() * 0.76);
    rockets.push({ x: x, y: H, vx: (Math.random() - 0.5) * 1.2, vy: -(H * 0.011 + Math.random() * H * 0.004 + 6),
                   ty: H * (0.12 + Math.random() * 0.32), c: COLORS[(Math.random() * COLORS.length) | 0] });
  }
  function burst(r) {
    var n = small ? 46 : 74, c2 = COLORS[(Math.random() * COLORS.length) | 0];
    for (var i = 0; i < n && sparks.length < MAX; i++) {
      var a = (i / n) * Math.PI * 2, sp = 1.6 + Math.random() * (small ? 3.2 : 4.4);
      sparks.push({ x: r.x, y: r.y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 1, d: 0.011 + Math.random() * 0.012, c: i % 3 ? r.c : c2 });
    }
  }
  function frame(t) {
    raf = requestAnimationFrame(frame);
    var dt = Math.min((t - (last || t)) / 16.7, 3); last = t;
    if (t > next) { launch(); if (Math.random() < 0.45) launch(); next = t + 380 + Math.random() * 420; }
    cx.globalCompositeOperation = "destination-out"; cx.fillStyle = "rgba(0,0,0,.22)"; cx.fillRect(0, 0, W, H);
    cx.globalCompositeOperation = "lighter";
    for (var i = rockets.length - 1; i >= 0; i--) {
      var r = rockets[i]; r.x += r.vx * dt; r.y += r.vy * dt; r.vy += 0.12 * dt;
      cx.fillStyle = r.c; cx.beginPath(); cx.arc(r.x, r.y, 2.2, 0, 6.283); cx.fill();
      if (r.y <= r.ty || r.vy >= 0) { burst(r); rockets.splice(i, 1); }
    }
    for (var j = sparks.length - 1; j >= 0; j--) {
      var p = sparks[j]; p.x += p.vx * dt; p.y += p.vy * dt; p.vx *= 0.985; p.vy = p.vy * 0.985 + 0.05 * dt; p.life -= p.d * dt;
      if (p.life <= 0) { sparks.splice(j, 1); continue; }
      cx.globalAlpha = p.life; cx.fillStyle = p.c; cx.beginPath(); cx.arc(p.x, p.y, 2, 0, 6.283); cx.fill();
    }
    cx.globalAlpha = 1;
  }
  launch(); launch(); raf = requestAnimationFrame(frame);
})();
