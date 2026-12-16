/* Telegram Mini Apps: the browser half every XPRS Mini App shares
   (docs/reusable.md, "Telegram Mini Apps"). The server half is the core's
   telegram_mini_app.dart, which checks what XprsTg.initData() hands it.

   A Mini App is a page a bot opens inside Telegram, each at its own path of
   the hub (hub1.xprs.dev/map/): XprsTg.app() says which. Outside Telegram
   nothing here does anything, and Telegram's script is never asked for.

   In the page's head, two script elements: the first holds this file (the
   build puts it where the TG marker is), the second calls XprsTg.tidy(),
   which gives the address back to the page. Telegram's own script is written
   between them and reads its launch data from the address first. (No
   closing script tag may appear in this file, not even in a comment: it is
   inlined into the page.)
   Once the page is up:
     XprsTg.start({back: fn})           full height, swipe-to-close off (a
                                        map pans), links to other sites
                                        handed to Telegram, Back calls fn
     XprsTg.paint(header, bar, back)    Telegram's header and bottom bar in
                                        the page's colours ('#rrggbb'), its
                                        Back button shown when back is true
     XprsTg.user(), XprsTg.initData()   who opened it, and Telegram's signed
                                        word for it
     XprsTg.keep(k, v), kept(k, cb)     Telegram's secure storage */
var XprsTg = (function () {
  var inside = /[#&]tgWebApp/.test(location.hash) || /[?&]tgWebApp/.test(location.search);
  if (inside) document.write('<script src="https://telegram.org/js/telegram-web-app.js"><\/script>');
  var w = null, was = '';

  /* The app this address names: the word of /<app>/, '' at the root. */
  function app() {
    return (/^\/([a-z][a-z0-9-]{1,30})\/$/.exec(location.pathname) || [])[1] || '';
  }

  function webApp() { return inside && window.Telegram && window.Telegram.WebApp || null; }

  /* What Telegram added to the address is its own; a start parameter
     (t.me/<bot>/<app>?startapp=p_X1ABCD, or dm_X1ABCD) becomes the page's
     own link (#p=X1ABCD, #dm=X1ABCD). */
  function tidy() {
    if (!inside) return;
    var t = webApp(), sp = (t && t.initDataUnsafe && t.initDataUnsafe.start_param) || '';
    var mine = function (p) { return p && p.indexOf('tgWebApp') !== 0; };
    var h = location.hash.slice(1).split('&').filter(mine);
    var q = location.search.slice(1).split('&').filter(mine);
    var m = /^(p|dm)_([A-Za-z0-9]{3,12})$/.exec(sp);
    if (m) h.push(m[1] + '=' + m[2].toUpperCase());
    try {
      history.replaceState(null, '', location.pathname + (q.length ? '?' + q.join('&') : '') +
        (h.length ? '#' + h.join('&') : ''));
    } catch (e) {}
  }

  /* True when the page is inside Telegram and now fits it. */
  function start(o) {
    if (w) return true;
    w = webApp();
    if (!w) return false;
    try { w.ready(); w.expand(); } catch (e) {}
    try { if (w.isVersionAtLeast('7.7')) w.disableVerticalSwipes(); } catch (e) {}
    try { if (o && o.back) w.BackButton.onClick(o.back); } catch (e) {}
    document.addEventListener('click', link, true);
    return true;
  }

  /* '#rrggbb' of a computed colour, which is what Telegram takes; '' for one
     that is mostly see-through. */
  function hex(c) {
    c = (c || '').trim();
    if (/^#[0-9a-f]{6}$/i.test(c)) return c;
    var m = /rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?/.exec(c);
    if (!m || (m[4] !== undefined && +m[4] < 0.5)) return '';
    return '#' + [m[1], m[2], m[3]].map(function (v) { return ('0' + (+v).toString(16)).slice(-2); }).join('');
  }

  function paint(header, bar, back) {
    if (!w) return;
    var now = header + '|' + bar + '|' + !!back;
    if (now === was) return;
    was = now;
    try { if (header) { w.setHeaderColor(header); w.setBackgroundColor(header); } } catch (e) {}
    try { if (bar && w.isVersionAtLeast('7.10')) w.setBottomBarColor(bar); } catch (e) {}
    try { if (back) w.BackButton.show(); else w.BackButton.hide(); } catch (e) {}
  }

  /* A link to another site would take the whole app away: Telegram opens it
     (a t.me link as Telegram's own), the page stays. */
  function link(e) {
    var a = e.target && e.target.closest && e.target.closest('a[href]');
    if (!a || !w) return;
    var u;
    try { u = new URL(a.getAttribute('href'), location.href); } catch (x) { return; }
    if (u.origin === location.origin || !/^https?:$/.test(u.protocol)) return;
    e.preventDefault(); e.stopPropagation();
    try { /^https:\/\/t\.me\//.test(u.href) ? w.openTelegramLink(u.href) : w.openLink(u.href); } catch (x) {}
  }

  /* Telegram's own storage for this app on this device: SecureStorage (the
     phone's keychain) where the client has it, DeviceStorage otherwise.
     keep(k, v); kept(k, cb) calls cb(value or ''). Nothing outside Telegram. */
  function store() {
    if (!w) return null;
    try {
      if (w.isVersionAtLeast('9.0')) return w.SecureStorage || w.DeviceStorage || null;
    } catch (e) {}
    return null;
  }
  function keep(k, v) {
    var s = store();
    if (!s) return;
    try { s.setItem(k, v, function () {}); } catch (e) {}
  }
  function kept(k, cb) {
    var s = store(), done = false;
    function end(v) { if (!done) { done = true; cb(v || ''); } }
    if (!s) return end('');
    try { s.getItem(k, function (err, v) { end(err ? '' : v); }); } catch (e) { end(''); }
    setTimeout(function () { end(''); }, 3000);
  }

  return {
    inside: inside, app: app, tidy: tidy, start: start, hex: hex, paint: paint,
    on: function () { return !!w; },
    /* Telegram's signed launch data, for the station to check
       (telegramInitDataCheck) before it believes who this is. */
    initData: function () { return w ? w.initData || '' : ''; },
    /* Who opened the app, as Telegram says it ({id, first_name, ...}), or
       null. Unchecked: a station or the person's phone checks initData. */
    user: function () { return (w && w.initDataUnsafe && w.initDataUnsafe.user) || null; },
    keep: keep, kept: kept
  };
})();
