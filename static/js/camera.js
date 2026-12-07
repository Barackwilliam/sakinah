/* Take a photo with the device camera instead of choosing a file.
   A button with data-camera="#input-id" opens the camera (front camera first, for a selfie); the member can switch to the
   back camera, use a 3 or 10 second timer, take the picture, retake it, and use it. The picture goes into that file input
   as if it had been chosen, and the input's "change" event fires, so the page does whatever it already does with a file.
   Every button reacts to the touch (it shrinks, glows and the phone gives a short buzz), so a tap is never in doubt.
   Without camera access (an old browser, or a page not on https) the phone's own camera opens through the file input. */
(function () {
  var t = window.gettext || function (s) { return s; };
  var box, video, canvas, still, stream, facing = 'user', target, timer = 0, counting = null;
  var ICON = {
    flip: '<svg viewBox="0 0 24 24"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M20 11a8 8 0 0 0-14.3-4.9L4 8m0-4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16m0 4v-4h-4"/></svg>',
    timer: '<svg viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/></g></svg>',
    again: '<svg viewBox="0 0 24 24"><path fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M3 12a9 9 0 1 0 3-6.7L3 8m0-5v5h5"/></svg>',
    use: '<svg viewBox="0 0 24 24"><path fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" d="m5 12.5 4.5 4.5L19 7.5"/></svg>',
    close: '<svg viewBox="0 0 24 24"><path stroke="currentColor" stroke-width="2.4" stroke-linecap="round" d="M6 6l12 12M18 6 6 18"/></svg>'
  };

  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html) e.innerHTML = html; return e; }
  function btn(cls, icon, label) {
    var b = el('button', 'cam-b ' + cls, '<span class="cam-i">' + (icon || '') + '</span>' + (label ? '<span class="cam-l">' + label + '</span>' : ''));
    b.type = 'button'; if (label) b.setAttribute('aria-label', label);
    return b;
  }
  function buzz() { try { navigator.vibrate && navigator.vibrate(12); } catch (_) {} }

  function build() {
    box = el('div', 'cam');
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', t('Take a photo'));
    box.hidden = true;
    var card = el('div', 'cam-card');
    var top = el('div', 'cam-top', '<b>' + t('Take a photo') + '</b>');
    var close = btn('cam-x', ICON.close); close.setAttribute('aria-label', t('Close')); top.append(close);
    var stage = el('div', 'cam-stage');
    video = el('video'); video.setAttribute('playsinline', ''); video.muted = true; video.autoplay = true;
    still = el('img', 'cam-still'); still.alt = ''; still.hidden = true;
    canvas = el('canvas');
    var guide = el('div', 'cam-guide', '<span>' + t('Keep your face inside the circle') + '</span>');
    var wait = el('div', 'cam-wait', '<i></i>');
    var count = el('div', 'cam-count'); count.hidden = true;
    var flash = el('div', 'cam-flash');
    var msg = el('p', 'cam-msg'); msg.hidden = true;
    stage.append(video, still, guide, wait, count, flash, msg);

    var bar = el('div', 'cam-bar');
    var flip = btn('cam-flip', ICON.flip, t('Switch camera'));
    var shoot = el('button', 'cam-shoot', '<i></i>'); shoot.type = 'button'; shoot.setAttribute('aria-label', t('Take photo'));
    var tmr = btn('cam-tmr', ICON.timer, t('Timer: off'));
    var again = btn('cam-again', ICON.again, t('Retake'));
    var use = btn('cam-use', ICON.use, t('Use this photo'));
    bar.append(flip, shoot, tmr, again, use);
    card.append(top, stage, bar);
    box.append(card);
    document.body.append(box);

    // a tap is felt and seen at once: the button sinks and glows while the finger is on it, even on iPhones
    box.addEventListener('pointerdown', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      b.classList.add('down'); buzz();
      var up = function () { setTimeout(function () { b.classList.remove('down'); }, 120); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); };
      addEventListener('pointerup', up); addEventListener('pointercancel', up);
    });

    function shooting(on) {
      shoot.hidden = flip.hidden = tmr.hidden = !on; again.hidden = use.hidden = on;
      video.hidden = !on; still.hidden = on; guide.hidden = !on; box.classList.toggle('done', !on);
    }
    function ready(on) { wait.hidden = on; shoot.disabled = !on; }
    function snap() {
      if (!video.videoWidth) return;
      canvas.width = video.videoWidth; canvas.height = video.videoHeight;
      var g = canvas.getContext('2d');
      g.setTransform(1, 0, 0, 1, 0, 0);
      if (facing === 'user') { g.translate(canvas.width, 0); g.scale(-1, 1); }   // a selfie is saved the way it looked on screen
      g.drawImage(video, 0, 0);
      flash.classList.remove('go'); void flash.offsetWidth; flash.classList.add('go');
      still.src = canvas.toDataURL('image/jpeg', 0.9);
      shooting(false);
    }
    function cancelCount() { clearInterval(counting); counting = null; count.hidden = true; shoot.classList.remove('busy'); }

    close.onclick = hide;
    box.addEventListener('click', function (e) { if (e.target === box) hide(); });
    document.addEventListener('keydown', function (e) {
      if (box.hidden) return;
      if (e.key === 'Escape') hide();
      if ((e.key === ' ' || e.key === 'Enter') && !shoot.hidden && document.activeElement === document.body) { e.preventDefault(); shoot.click(); }
    });
    flip.onclick = function () { cancelCount(); facing = facing === 'user' ? 'environment' : 'user'; start(); };
    tmr.onclick = function () {
      timer = timer === 0 ? 3 : timer === 3 ? 10 : 0;
      tmr.querySelector('.cam-l').textContent = timer ? t('Timer: %s s').replace('%s', timer) : t('Timer: off');
      tmr.classList.toggle('on', !!timer);
    };
    shoot.onclick = function () {
      if (counting) { cancelCount(); return; }   // a second tap stops the countdown
      if (!timer) { snap(); return; }
      var n = timer; count.textContent = n; count.hidden = false; shoot.classList.add('busy');
      counting = setInterval(function () {
        n -= 1;
        if (n <= 0) { cancelCount(); snap(); return; }
        count.textContent = n; count.classList.remove('tick'); void count.offsetWidth; count.classList.add('tick');
      }, 1000);
    };
    again.onclick = function () { shooting(true); };
    use.onclick = function () {
      use.classList.add('busy');
      canvas.toBlob(function (blob) {
        use.classList.remove('busy');
        var file = new File([blob], 'camera-' + Date.now() + '.jpg', { type: 'image/jpeg' });
        try {
          var dt = new DataTransfer(); dt.items.add(file); target.files = dt.files;
        } catch (e) { hide(); fallback(); return; }
        hide();
        target.dispatchEvent(new Event('change', { bubbles: true }));
      }, 'image/jpeg', 0.9);
    };
    box.shooting = shooting; box.ready = ready; box.msg = msg; box.cancelCount = cancelCount;
  }

  function stop() { if (stream) stream.getTracks().forEach(function (k) { k.stop(); }); stream = null; }
  function hide() { if (box.cancelCount) box.cancelCount(); stop(); box.hidden = true; document.body.classList.remove('cam-open'); }

  function start() {
    stop();
    box.msg.hidden = true; box.ready(false);
    navigator.mediaDevices.getUserMedia({ video: { facingMode: facing, width: { ideal: 1280 }, height: { ideal: 1280 } }, audio: false })
      .then(function (s) {
        stream = s; video.srcObject = s;
        video.classList.toggle('mirror', facing === 'user');
        box.classList.toggle('back', facing !== 'user');
        box.shooting(true);
        video.onloadeddata = function () { box.ready(true); };
      })
      .catch(function () {
        box.ready(true);
        box.msg.textContent = t('Allow camera access in your browser to take a photo.');
        box.msg.hidden = false;
      });
  }

  function fallback() {   // the phone's own camera, through the file input
    target.setAttribute('capture', facing);
    target.click();
    setTimeout(function () { target.removeAttribute('capture'); }, 1000);
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-camera]');
    if (!b) return;
    e.preventDefault();
    target = document.querySelector(b.getAttribute('data-camera'));
    if (!target) return;
    facing = 'user';
    if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.DataTransfer)) { fallback(); return; }
    if (!box) build();
    box.hidden = false; document.body.classList.add('cam-open');
    box.shooting(true);
    start();
  });
})();
