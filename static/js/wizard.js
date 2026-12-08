/* Guided profile set-up (members/templates/members/setup.html).
   - Live progress: the percentage, ring and bar climb while the member types, before saving
     (members/setup.py live() gives the starting point and what each part of the step is worth).
   - Says exactly what is missing: a character counter under fields with a minimum length, and a hint naming the field
     that still holds the Next button back.
   - Fast steps: Next, Skip, Back, the stepper and photo uploads go through fetch (header X-Wizard). The server answers
     with the next step's page in the same request, and only the main area is swapped: one round trip, no full reload.
     Big phone photos are shrunk in the browser before they are sent. */
(function () {
  var calm = matchMedia('(prefers-reduced-motion: reduce)').matches, shown = null, said = {}, tween, busy = false;
  var $ = function (id) { return document.getElementById(id); };
  function fmt(s, o) { return String(s || '').replace(/\{(\w+)\}/g, function (_, k) { return o[k]; }); }

  /* ---------- live progress ---------- */
  function wzData() { var el = $('wz-live'); return el ? JSON.parse(el.textContent) : null; }
  function val(form, name) {
    var e = form.querySelector('[name="' + name + '"]'); if (!e) return '';
    return e.type === 'checkbox' ? (e.checked ? '1' : '') : (e.value || '').trim();
  }
  function ok(form, rule) {
    if (rule[0] === 'all') return rule[1].every(function (f) { return val(form, f); });
    if (rule[0] === 'any') return rule[1].some(function (f) { return val(form, f); });
    if (rule[0] === 'min') return val(form, rule[1]).length >= rule[2];
    return false;                                   // photo parts are already counted in base
  }
  function target(form, d) {
    var t = d.base;
    d.parts.forEach(function (p) { if (p.rule[0].indexOf('photo') !== 0 && ok(form, p.rule)) t += p.w; });
    return Math.min(100, Math.round(t));
  }
  function paint(v) {
    $('wz-pct').textContent = Math.round(v); $('wz-arc').style.strokeDashoffset = 100 - v; $('wz-fill').style.width = v + '%';
    document.querySelectorAll('.wz-flag').forEach(function (f) { f.classList.toggle('hit', v >= +f.dataset.at); });
  }
  function animate(to) {
    cancelAnimationFrame(tween);
    if (calm || shown === null) { shown = to; paint(to); return; }
    var from = shown, t0 = performance.now();
    (function step(t) { var k = Math.min(1, (t - t0) / 500), e = 1 - Math.pow(1 - k, 3); shown = from + (to - from) * e; paint(shown); if (k < 1) tween = requestAnimationFrame(step); })(t0);
  }
  function say(text) {
    var toast = $('wz-toast'); if (!toast) return;
    toast.textContent = text; toast.hidden = false; toast.classList.remove('in'); void toast.offsetWidth; toast.classList.add('in');
    clearTimeout(say.t); say.t = setTimeout(function () { toast.hidden = true; }, 4200);
  }
  function burst(n) {
    var card = $('wz-card'); if (calm || !card) return;
    var box = document.createElement('div'); box.className = 'wz-conf';
    for (var i = 0; i < n; i++) {
      var p = document.createElement('i');
      p.style.setProperty('--x', (Math.random() * 2 - 1) * 260 + 'px'); p.style.setProperty('--y', (-120 - Math.random() * 220) + 'px');
      p.style.setProperty('--r', (Math.random() * 720 - 360) + 'deg'); p.style.setProperty('--d', (0.9 + Math.random() * 0.8) + 's');
      p.style.background = ['#00831e', '#d0186b', '#d4a62a', '#2fb34f'][i % 4]; box.appendChild(p);
    }
    card.appendChild(box); setTimeout(function () { box.remove(); }, 2000);
  }

  /* ---------- what is still missing ---------- */
  function fieldName(el) { var l = el.closest('.ff'); var s = l && l.querySelector('span'); return s ? s.textContent.replace('*', '').trim() : ''; }
  function problem(el) {
    var v = (el.value || '').trim(), min = +el.getAttribute('minlength') || 0;
    if (el.required && !v) return { kind: 'empty' };
    if (min && v && v.length < min) return { kind: 'short', n: min - v.length, min: min };
    if (el.validity && (el.validity.badInput || el.validity.rangeUnderflow || el.validity.rangeOverflow || el.validity.typeMismatch)) return { kind: 'bad' };
    return null;
  }
  function counter(el, wz) {          // "12 of 40 characters" under a field with a minimum length
    var min = +el.getAttribute('minlength') || 0; if (!min) return;
    var c = el.parentNode.querySelector('.wz-cnt');
    if (!c) { c = document.createElement('div'); c.className = 'wz-cnt'; c.innerHTML = '<i><b></b></i><span></span>'; el.insertAdjacentElement('afterend', c); }
    var n = (el.value || '').trim().length, done = n >= min;
    c.classList.toggle('ok', done);
    c.querySelector('b').style.width = Math.min(100, n / min * 100) + '%';
    c.querySelector('span').textContent = done ? fmt(wz.dataset.tcharsok, { n: n }) : fmt(wz.dataset.tchars, { n: n, min: min, left: min - n });
  }

  function update() {
    var wz = $('wz'), form = $('wzf'), d = wzData(); if (!wz || !form || !d) return;
    var to = target(form, d);
    [[d.essential, 't80'], [d.packages, 't85']].forEach(function (m) {
      if (shown !== null && shown < m[0] && to >= m[0] && !said[m[0]] && d.base < m[0]) { said[m[0]] = 1; say(wz.dataset[m[1]]); burst(24); }
    });
    animate(to);
    if (!wz.querySelector('.wz-fields')) return;
    var first = null;
    form.querySelectorAll('.wz-fields .ff').forEach(function (l) {
      var i = l.querySelector('input,select,textarea'); if (!i || i.type === 'hidden' || i.type === 'checkbox') return;
      var p = problem(i); l.classList.toggle('ok', !p && !!(i.value || '').trim());
      counter(i, wz);
      if (p && !first) first = { el: i, p: p };
    });
    var go = $('wz-go'), hint = $('wz-hint'), ready = !first;
    go.disabled = !ready; go.classList.toggle('ready', ready);
    if (first) {
      var name = fieldName(first.el);
      hint.textContent = first.p.kind === 'short' ? fmt(wz.dataset.tshort, { field: name, n: first.p.n, min: first.p.min })
                                                  : fmt(wz.dataset.tempty, { field: name });
      if (wz.dataset.optional) hint.textContent += ' ' + wz.dataset.tskip;
    }
    hint.classList.toggle('hide', ready);
    var startMin = +wz.dataset.minutes, steps = Math.max(1, document.querySelectorAll('.wz-steps li:not(.done)').length);
    var left = startMin - (ready ? Math.max(1, Math.round(startMin / steps)) : 0);
    $('wz-min').textContent = fmt(wz.dataset.tmin, { m: Math.max(left, 0) });
  }

  function init() {
    var wz = $('wz'); if (!wz) return;
    said = {}; if (shown === null) shown = +$('wz-pct').textContent;
    if (wz.querySelector('.wz-fields')) update(); else animate(target(document.createElement('form'), wzData()));
    if (wz.dataset.party) setTimeout(function () { burst(60); }, 250);
    var card = $('wz-card'); if (card && !calm) { card.classList.remove('enter'); void card.offsetWidth; card.classList.add('enter'); }
  }

  /* ---------- fast steps ---------- */
  function loading(on) {
    var bar = document.querySelector('.wz-load');
    if (!bar) { bar = document.createElement('div'); bar.className = 'wz-load'; document.body.appendChild(bar); }
    bar.classList.toggle('on', on);
    var wz = $('wz'); if (wz) wz.classList.toggle('busy', on);
    var card = $('wz-card'); if (card && on && !calm) card.classList.add('leaving');
  }
  function swap(html, url, push) {
    var doc = new DOMParser().parseFromString(html, 'text/html');
    var fresh = doc.querySelector('main.mmain'), main = document.querySelector('main.mmain');
    if (!fresh || !main) { location.href = url; return; }
    document.documentElement.classList.add('wz-fast');
    main.innerHTML = fresh.innerHTML;
    document.title = doc.title;
    if (push && url !== location.pathname) history.pushState({ wz: 1 }, '', url);
    var wz = $('wz'); if (wz && wz.getBoundingClientRect().top < 0) wz.scrollIntoView({ behavior: calm ? 'auto' : 'smooth' });
    init();
  }
  function send(url, opts, push) {
    if (busy) return; busy = true; loading(true);
    opts = opts || {}; opts.headers = { 'X-Wizard': '1' }; opts.credentials = 'same-origin';
    fetch(url, opts).then(function (r) {
      var go = r.headers.get('X-Wz-Go'), at = r.headers.get('X-Wz-Url');
      if (go) { location.href = go; return; }
      if (!at) { location.href = r.url; return; }           // signed out, or anything unexpected: a normal page load
      return r.text().then(function (html) { busy = false; loading(false); swap(html, at, push); });
    }).catch(function () {
      busy = false; loading(false);
      var card = $('wz-card'); if (card) card.classList.remove('leaving');
      var wz = $('wz'); say(wz ? wz.dataset.tnet : 'Network error');
    });
  }
  document.addEventListener('submit', function (e) {
    var form = e.target; if (!form.closest || !form.closest('#wz') || !window.fetch) return;
    e.preventDefault();
    var skip = e.submitter && e.submitter.value === 'skip', go = $('wz-go');
    if (!skip && go && go.disabled && form.id === 'wzf') return;
    var fd = new FormData(form); if (e.submitter && e.submitter.name) fd.set(e.submitter.name, e.submitter.value);
    send(form.getAttribute('action') || location.pathname, { method: 'POST', body: fd }, true);
  });
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('#wz a[href*="/profile/setup/"]');
    if (!a || !window.fetch || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault(); send(a.getAttribute('href'), { method: 'GET' }, true);
  });
  document.addEventListener('input', function (e) { if (e.target.closest && e.target.closest('#wzf')) update(); });
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (t.closest && t.closest('#wzf')) { update(); return; }
    if (t.id !== 'wzimg' || !t.files || !t.files[0]) return;
    var form = t.form; shrink(t.files[0]).then(function (f) {
      if (!window.fetch) { form.submit(); return; }
      var fd = new FormData(form); fd.set('image', f, f.name);
      send(location.pathname, { method: 'POST', body: fd }, true);
    });
  });
  window.addEventListener('popstate', function () { if ($('wz')) location.reload(); });

  /* a phone photo can be 5-10 MB: send at most 1600 px, which is plenty for a profile, so the upload takes a moment */
  function shrink(file) {
    return new Promise(function (done) {
      if (!/^image\/(jpeg|png|webp)$/.test(file.type) || file.size < 700 * 1024 || !window.createImageBitmap) { done(file); return; }
      createImageBitmap(file, { imageOrientation: 'from-image' }).then(function (img) {
        var k = Math.min(1, 1600 / Math.max(img.width, img.height)), c = document.createElement('canvas');
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        c.toBlob(function (b) {
          done(b && b.size < file.size ? new File([b], (file.name || 'photo').replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' }) : file);
        }, 'image/jpeg', 0.88);
      }).catch(function () { done(file); });
    });
  }

  init();
})();
