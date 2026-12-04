// One WebSocket per signed-in page for live updates (core/live.py). Each nudge from the server is re-sent on the page as a
// "live" event, e.g. {t: "msg", member: 12}, {t: "seen", member: 12}, {t: "call", id: 5, status: "ringing"}, {t: "sig", id: 5}.
// The scripts that already poll (chat, incoming calls, the call screen) listen for it and fetch at once; their own polling
// stays on as a slower backup. window.live.on tells them whether the socket is connected right now.
(function () {
  if (!('WebSocket' in window) || window.live) return;
  const live = window.live = { on: false };
  let ws, wait = 1000, beat;
  const url = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/live/';

  function open() {
    try { ws = new WebSocket(url); } catch (_) { return retry(); }
    ws.onopen = () => {
      live.on = true; wait = 1000;
      clearInterval(beat); beat = setInterval(() => { if (ws.readyState === 1) ws.send('{"t":"ping"}'); }, 25000);
      dispatchEvent(new CustomEvent('live', { detail: { t: 'open' } }));   // catch up on anything missed while away
    };
    ws.onmessage = (e) => {
      let d; try { d = JSON.parse(e.data); } catch (_) { return; }
      if (d.t !== 'pong') dispatchEvent(new CustomEvent('live', { detail: d }));
    };
    ws.onclose = (e) => {
      live.on = false; clearInterval(beat);
      if (e.code === 4401) return;                                   // signed out: nothing to listen for
      retry();
    };
  }
  function retry() { setTimeout(open, wait); wait = Math.min(wait * 2, 30000); }
  // a phone that wakes up or comes back online reconnects straight away
  addEventListener('online', () => { if (!live.on) { wait = 1000; open(); } });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && ws && ws.readyState > 1) { wait = 1000; open(); } });
  open();
})();
