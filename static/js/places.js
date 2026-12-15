/* Country + region (core/places.py RegionWidget): Tanzania shows the regions dropdown and the label "Mkoa"; any other
   country shows a text box, the country's own word for a region (County, State...) and a short example under it. */
(function () {
  function setup(box) {
    var form = box.closest('form') || document;
    var c = form.querySelector('[name="' + box.dataset.countryField + '"]');
    if (!c || box.dataset.ready) return;
    box.dataset.ready = '1';
    var sel = box.querySelector('[data-region-tz]'), txt = box.querySelector('[data-region-text]');
    var labels = JSON.parse(box.dataset.labels || '{}'), hints = JSON.parse(box.dataset.hints || '{}');
    var examples = JSON.parse(box.dataset.examples || '{}'), id = box.dataset.id;
    var wrap = box.closest('.fld,.ff,.hf,.af2');
    var lab = wrap && (wrap.matches('.fld') ? wrap.querySelector('label') : wrap.querySelector(':scope>span'));
    var hint = document.createElement('small');
    hint.className = 'rgn-hint';
    (box.closest('.ctl') || box).after(hint);
    function on(el, yes) { el.disabled = !yes; el.style.display = yes ? '' : 'none'; if (id) el.id = yes ? id : id + (el === sel ? '_tz' : '_text'); }
    function apply(first) {
      var code = c.value || 'TZ', tz = code === 'TZ';
      on(sel, tz); on(txt, !tz);
      if (!tz) {
        txt.placeholder = examples[code] || '';
        if (!first && sel.options.length && txt.value === sel.value) txt.value = '';
      }
      if (lab) {
        for (var n = lab.firstChild; n; n = n.nextSibling) if (n.nodeType === 3 && n.nodeValue.trim()) { n.nodeValue = (labels[code] || labels['*']) + (n.nextSibling ? ' ' : ''); break; }
      }
      hint.textContent = tz ? '' : (hints[code] || '');
      hint.style.display = tz ? 'none' : '';
    }
    c.addEventListener('change', function () { apply(false); });
    apply(true);
  }
  function all() { document.querySelectorAll('[data-region]').forEach(setup); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', all); else all();
  // forms that arrive later (the profile wizard swaps pages in, the sign-up modal) are set up when touched
  document.addEventListener('focusin', function (e) { var f = e.target.closest && e.target.closest('form'); if (f) f.querySelectorAll('[data-region]').forEach(setup); });
  window.SakinahPlaces = all;
})();
