#!/usr/bin/env python3
"""Links and link cards in the web chat, against the mock station.

    python3 tool/build.py && python3 test/linkcard_smoke.py

  - a web address in somebody's words is a link (it was plain text);
  - a message sent with a link carries the card the station made, as the
    app's does: the words, a blank line, the card's line, its picture as the
    message's file, in parts signed once when it no longer fits one packet;
  - the sender sees it at once, the link a link and the picture under it;
  - a station that makes no cards: the message goes as it was written.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp import Cdp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BROWSER = os.environ.get('WEBCHAT_BROWSER', 'chromium')
PROF = os.path.expanduser('~/snap/chromium/common/webchat-linkcard-prof' if BROWSER == 'chromium'
                          else '~/.cache/webchat-linkcard-prof')
PORT = 8797
URL = 'http://127.0.0.1:%d/' % PORT
LS = ' '
fails = 0


def check(ok, what, extra=None):
    global fails
    print(('  [PASS] ' if ok else '  [FAIL] ') + what + (('  -- ' + str(extra)) if (extra and not ok) else ''))
    fails += 0 if ok else 1


def _die_with_parent():
    import ctypes
    import signal
    ctypes.CDLL('libc.so.6').prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG


def sent():
    return json.loads(urllib.request.urlopen(URL + '__sent', timeout=5).read())


def joined(wires, ts_mark):
    """The words of the message whose parts carry [ts_mark], rejoined (7.6)."""
    parts = [w for w in wires if ts_mark in w and ' n:' in w]
    if not parts:
        whole = [w for w in wires if ts_mark in w]
        return (whole[-1].split(' m:', 1)[1] if whole else None), whole
    parts.sort(key=lambda w: int(w.split(' n:')[1].split('/')[0]))
    return ' '.join(p.split(' m:', 1)[1] for p in parts), parts


shutil.rmtree(PROF, ignore_errors=True)
env = dict(os.environ, MOCK_LINKCARD='1')
station = subprocess.Popen([sys.executable, os.path.join(ROOT, 'contract', 'mock_station.py'),
                            str(PORT)], env=env, preexec_fn=_die_with_parent)
time.sleep(1)
c = None
try:
    # A message as the app sends it: words with a link, a blank line, the card.
    pic = 'file:' + 'A' * 43 + '.jpg'
    app_words = 'see https://example.org/solar' + LS + LS + 'Solar at home — Panels on the shed.'
    urllib.request.urlopen(urllib.request.Request(URL + '__rows', method='POST', data=json.dumps([{
        'id': 'apcard', 'ts': int(time.time()) - 60, 'bearer': 'lan', 'rssi': 0, 'from': 'X1APPS',
        'to': '', 'type': 'message', 'sig': 'verified', 'own': False,
        'wire': 't:message f:X1APPS ts:2026-12-05_10:00:00 scope:local file:%s m:%s' % (pic[5:], app_words)}]).encode()), timeout=5)

    c = Cdp(BROWSER, PROF)
    c.attach()
    c.classic()
    # The station's first answer about itself is lost as the page loads (a
    # weak link): the page asks again, and is not left without a session.
    c.send('Network.setBlockedURLs', {'urls': ['*leaflet*', '*/api/services*']})
    c.load(URL)
    time.sleep(2)
    check(c.eval('canSession') is False, 'no answer yet, no session yet')
    c.send('Network.setBlockedURLs', {'urls': ['*leaflet*']})
    check(c.wait("canSign()&&!!sess", 25), 'the page asks again and gets its key and a session, no reload')
    check(c.eval('canCard') is True, 'the station says it makes link cards')
    c.eval("switchRoom('local')")
    check(c.wait("!!document.querySelector('#msgs a[href=\"https://example.org/solar\"]')", 8),
          "a link in somebody's words is a link")
    # The picture is fetched from the station by reference; this one is not
    # held there, so the page shows its "not on this station" placeholder.
    check(c.eval("!!document.querySelector('#msgs .att .mdimg, #msgs .att .mdph')") is True,
          "the app's card picture has its place under the words")

    print('a message with a link')
    before = len(sent())
    c.eval("el('txt').value='look https://example.com/storm and tell me';sendMsg()")
    check(c.wait("[].some.call(document.querySelectorAll('#msgs .words'),function(e){return e.textContent.indexOf('Antenna survives')>=0})", 15),
          'the sender sees the card at once')
    time.sleep(1.5)
    new = sent()[before:]
    msg = [w for w in new if w.startswith('t:message ') and ('look https' in w or ' n:' in w)]
    ts = msg[0].split(' ts:')[1].split(' ')[0] if msg else 'none'
    words, wires = joined(new, 'ts:' + ts)
    check(words == 'look https://example.com/storm and tell me' + LS + LS +
          'Antenna survives the storm — A dipole on the ridge kept working.',
          'the words, a blank line, the card\'s line', repr(words))
    check(all(' file:' in w for w in wires) and len(wires) >= 1, 'every part carries the picture as its file', wires)
    signed = [w for w in wires if ' sig:' in w]
    check(len(signed) == 1 and (len(wires) == 1 or signed[0] == wires[-1]),
          'signed once, on the last part', [w[:60] for w in wires])
    check(c.eval("!!document.querySelector('#msgs a[href=\"https://example.com/storm\"]')") is True,
          'its link is a link')

    print('a station that makes no cards')
    c.eval('canCard=false')
    before = len(sent())
    c.eval("el('txt').value='plain https://example.com/x';sendMsg()")
    time.sleep(2)
    new = [w for w in sent()[before:] if w.startswith('t:message ')]
    check(len(new) == 1 and new[0].endswith('m:plain https://example.com/x') and ' file:' not in new[0],
          'the message goes as it was written', new)
finally:
    if c:
        c.close()
    station.kill()
print('\n%s' % ('ALL PASSED' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
