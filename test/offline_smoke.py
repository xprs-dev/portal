#!/usr/bin/env python3
"""Both pages with the internet cut off, in headless Chromium against the mock.

    python3 tool/build.py && python3 test/offline_smoke.py [SHOTS_DIR]

The browser resolves no name but 127.0.0.1 (--host-resolver-rules), so a
page that still asked a CDN would show it here. Checks:
  - the full page (a server's, an app's) draws its map from the station's own
    /lib/: the page becomes the map, with the stations on it;
  - the board page (MOCK_PAGE=lite, nothing at /lib/) never asks for a map
    library, keeps the classic layout, and its Map view, named Stations, is
    the list with counts, chips and search;
  - neither asks anything of another origin.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cdp import Cdp  # noqa: E402

ROOT = os.path.dirname(HERE)
PORT = 8791
PROF = os.path.expanduser('~/snap/chromium/common/webchat-offline-prof')
SHOTS = sys.argv[1] if len(sys.argv) > 1 else ''
fails = 0


def check(ok, what):
    global fails
    print(('  [PASS] ' if ok else '  [FAIL] ') + what)
    fails += 0 if ok else 1


B = '█'
now = int(time.time())
rows = []
for i, (lat, lon) in enumerate([(49.41, 8.69), (49.48, 8.47), (52.52, 13.40), (38.72, -9.14), (48.14, 11.58)]):
    call = 'X1OFF%d' % i
    rows.append({'ts': now - 120 * i, 'type': 'identity', 'from': call, 'to': '', 'sig': 'verified',
                 'wire': 't:identity f:%s ts:x nick:off%d pos:%.2f,%.2f acc:1000 sig:x' % (call, i, lat, lon)})
rows.append({'ts': now - 30, 'type': 'service', 'from': 'X3ARCH', 'to': '', 'sig': 'verified',
             'wire': 't:service f:X3ARCH serve:relay,archive source:solar pos:49.40,8.70 ts:x sig:x'})
OFFLINE = ['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1']


def run(lite):
    name = 'board page' if lite else 'full page'
    print(name)
    env = dict(os.environ, MOCK_PAGE='lite' if lite else 'full')
    mock = subprocess.Popen([sys.executable, os.path.join(ROOT, 'contract', 'mock_station.py'), str(PORT)], env=env)
    c = None
    try:
        for _ in range(50):   # the mock up (the last one's port freed)
            try:
                urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:%d/__rows' % PORT,
                                                              data=json.dumps(rows).encode(), method='POST')).read()
                break
            except OSError:
                time.sleep(0.2)
        c = Cdp(os.environ.get('WEBCHAT_BROWSER', 'chromium'), PROF, OFFLINE)
        E = c.eval
        c.attach()
        c.watch.add('Network.requestWillBeSent')
        c.send('Network.enable')
        c.send('Emulation.setDeviceMetricsOverride', {'width': 412, 'height': 860, 'deviceScaleFactor': 2, 'mobile': True})
        c.load('http://127.0.0.1:%d/' % PORT)
        if lite:
            c.wait("typeof NOMAP!=='undefined'", 20)
            check(E("NOMAP===true"), 'is the page without the map')
            time.sleep(3)
            check(not E("mapui") and not E("!!window.L"), 'no map: Leaflet never loaded, the layout stays')
            label = E("(document.querySelector('[onclick=\"openView(\\'map\\')\"]')||{}).textContent")
            check(label == 'Stations', 'the menu says Stations: %r' % label)
            E("openView('map')")
            c.wait("mapAll.length>=6", 30)
            time.sleep(1)
            check(not E("!!document.getElementById('mapbox')"), 'the view has no map box')
            # The mock's own stations are there too: ours are six of them.
            listed = E("Array.prototype.map.call(document.querySelectorAll('#maplist .maprow'),function(r){return r.innerText}).join('|')")
            ours = [x for x in listed.split('|') if x.startswith(('X1OFF', 'X3ARCH'))]
            check(len(ours) == 6, 'the list shows the six stations: %d' % len(ours))
            n = E("mapAll.filter(mapFresh).length")
            found = E("(document.querySelector('.mapfound')||{}).textContent")
            check(('%d stations in the last 24 h' % n) in (found or ''), 'with the count: %r' % found)
            far = [x for x in ours if ' km' in x]
            check(len(far) >= 5 or not E("!!stationPos"),
                  'how far each is, where the station says where it is: %s' % ('; '.join(far) or 'station has no place'))
            chips = E("document.getElementById('mapchips').innerText")
            check('Archivers' in chips and 'Says where' in chips, 'and the chips: %r' % chips.replace('\n', ' '))
            E("var g=document.getElementById('mapgo');g.value='off3';g.oninput()")
            time.sleep(0.3)
            n = E("document.querySelectorAll('#maplist .maprow').length")
            check(n == 1, 'search finds one: %d' % n)
        else:
            c.wait("typeof mapui!=='undefined'&&mapui&&mapAll.length>=6", 40)
            check(E("!!window.L&&!!mapObj"), 'Leaflet came from the station: the page is the map')
            c.wait("!!window.pmtiles&&!!window.protomapsL", 20)
            check(True, 'and the tile libraries too')
            marks = E("document.querySelectorAll('.leaflet-interactive,.mapcnt,.maparch').length")
            check(marks > 0, 'the stations are drawn on it: %d marks' % marks)
        if SHOTS:
            import base64
            open(os.path.join(SHOTS, 'offline_%s.png' % ('lite' if lite else 'full')), 'wb').write(
                base64.b64decode(c.send('Page.captureScreenshot')['data']))
        urls = [e['params']['request']['url'] for e in c.events if e['method'] == 'Network.requestWillBeSent']
        away = [u for u in urls if not u.startswith(('http://127.0.0.1:%d/' % PORT, 'data:', 'blob:'))]
        check(not away, 'asked nothing of another origin (%d requests)%s' % (len(urls), ''.join('\n      ' + u for u in away)))
        libs = [u for u in urls if '/lib/' in u]
        if lite:
            check(not libs, 'asked for no map library')
        else:
            check(len(libs) == 4, 'its four libraries from /lib/: %s' % ', '.join(u.split('/lib/')[1] for u in libs))
    finally:
        if c:
            c.close()
        mock.terminate()
        mock.wait()


run(lite=True)
run(lite=False)
print('\n%s' % ('ALL PASS' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
