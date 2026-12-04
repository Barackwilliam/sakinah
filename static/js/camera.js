/* Take a photo with the device camera instead of choosing a file.
   A button with data-camera="#input-id" opens the camera (front camera first, for a selfie); the member can switch to the
   back camera, take the picture, retake it, and use it. The picture goes into that file input as if it had been chosen,
   and the input's "change" event fires, so the page does whatever it already does with a chosen file.
   Without camera access (an old browser, or a page not on https) the phone's own camera opens through the file input. */
(function () {
  var t = window.gettext || function (s) { return s; };
  var box, video, canvas, still, stream, facing = 'user', target;

  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html) e.innerHTML = html; return e; }

  function build() {
    box = el('div', 'cam');
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', t('Take a photo'));
    box.hidden = true;
    var card = el('div', 'cam-card');
    var stage = el('div', 'cam-stage');
    video = el('video'); video.setAttribute('playsinline', ''); video.muted = true; video.autoplay = true;
    still = el('img', 'cam-still'); still.alt = ''; still.hidden = true;
    canvas = el('canvas');
    var msg = el('p', 'cam-msg'); msg.hidden = true;
    stage.append(video, still, msg);
    var bar = el('div', 'cam-bar');
    var close = el('button', 'cam-x', '&times;'); close.type = 'button'; close.setAttribute('aria-label', t('Close'));
    var flip = el('button', 'cam-flip', '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M20 5h-3.2L15 3H9L7.2 5H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2zm-8 13a5 5 0 0 1-4.6-3H5l3-3 3 3H9.6A3 3 0 0 0 15 13.6l1.5 1.5A5 5 0 0 1 12 18zm4.6-4.6L13 10.4h1.4A3 3 0 0 0 9 11.4L7.5 9.9A5 5 0 0 1 16.6 11H19z"/></svg>');
    flip.type = 'button'; flip.title = t('Switch camera'); flip.setAttribute('aria-label', t('Switch camera'));
    var shoot = el('button', 'cam-shoot'); shoot.type = 'button'; shoot.setAttribute('aria-label', t('Take photo'));
    var again = el('button', 'btn btn-o cam-again', t('Retake')); again.type = 'button'; again.hidden = true;
    var use = el('button', 'btn cam-use', t('Use this photo')); use.type = 'button'; use.hidden = true;
    bar.append(flip, shoot, again, use);
    card.append(close, stage, bar);
    box.append(card);
    document.body.append(box);

    function shooting(on) { shoot.hidden = flip.hidden = !on; again.hidden = use.hidden = on; video.hidden = !on; still.hidden = on; }
    close.onclick = hide;
    box.addEventListener('click', function (e) { if (e.target === box) hide(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !box.hidden) hide(); });
    flip.onclick = function () { facing = facing === 'user' ? 'environment' : 'user'; start(); };
    shoot.onclick = function () {
      if (!video.videoWidth) return;
      canvas.width = video.videoWidth; canvas.height = video.videoHeight;
      var g = canvas.getContext('2d');
      if (facing === 'user') { g.translate(canvas.width, 0); g.scale(-1, 1); }   // a selfie is saved the way it looked on screen
      g.drawImage(video, 0, 0);
      still.src = canvas.toDataURL('image/jpeg', 0.9);
      shooting(false);
    };
    again.onclick = function () { shooting(true); };
    use.onclick = function () {
      canvas.toBlob(function (blob) {
        var file = new File([blob], 'camera-' + Date.now() + '.jpg', { type: 'image/jpeg' });
        try {
          var dt = new DataTransfer(); dt.items.add(file); target.files = dt.files;
        } catch (e) { hide(); fallback(); return; }
        hide();
        target.dispatchEvent(new Event('change', { bubbles: true }));
      }, 'image/jpeg', 0.9);
    };
    box.shooting = shooting; box.msg = msg;
  }

  function stop() { if (stream) stream.getTracks().forEach(function (k) { k.stop(); }); stream = null; }
  function hide() { stop(); box.hidden = true; document.body.classList.remove('cam-open'); }

  function start() {
    stop();
    box.msg.hidden = true;
    navigator.mediaDevices.getUserMedia({ video: { facingMode: facing, width: { ideal: 1280 }, height: { ideal: 1280 } }, audio: false })
      .then(function (s) {
        stream = s; video.srcObject = s;
        video.classList.toggle('mirror', facing === 'user');
        box.shooting(true);
      })
      .catch(function () {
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
