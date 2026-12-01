#!/usr/bin/env python3
"""A newcomer opens Global on a station where everyone writes in it.

    python3 tool/build.py && python3 test/newcomer_smoke.py

The station tells a visitor may_write only once they have a session, and a
new visitor's session comes seconds after the page (a new key, the station
hearing it). Before the fix, the page shut Global as read-only in between and,
when the session came, took the bar away but left the message field disabled:
only a reload let a newcomer write. Checks, in a fresh browser profile:
  - before the session: no read-only bar, the field enabled;
  - after it: the same, and a message sent goes out;
  - Regional (asked): the bar says so and the field is disabled, together.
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
PROF = os.path.expanduser('~/snap/chromium/common/webchat-newcomer-prof' if BROWSER == 'chromium'
                          else '~/.cache/webchat-newcomer-prof')
PORT = 8793
URL = 'http://127.0.0.1:%d/' % PORT
fails = 0


def check(ok, what, extra=None):
    global fails
    print(('  [PASS] ' if ok else '  [FAIL] ') + what + (('  -- ' + str(extra)) if (extra and not ok) else ''))
    fails += 0 if ok else 1


def _die_with_parent():
    import ctypes
    import signal
    ctypes.CDLL('libc.so.6').prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG


OPEN = "!el('txt').disabled&&el('shutbar').className!=='on'"
SHUT = "el('txt').disabled&&el('shutbar').className==='on'"

shutil.rmtree(PROF, ignore_errors=True)  # a newcomer: no key, no session
env = dict(os.environ, MOCK_ROOMS='1', MOCK_SESSION_DELAY='4')
station = subprocess.Popen([sys.executable, os.path.join(ROOT, 'contract', 'mock_station.py'),
                            str(PORT)], env=env, preexec_fn=_die_with_parent)
time.sleep(1)
c = None
try:
    c = Cdp(BROWSER, PROF)
    c.attach()
    c.classic()
    c.load(URL)
    check(c.wait("!!roomAccess", 10), 'the station said its room rules')
    c.eval("switchRoom('global')")
    check(c.eval("!sess"), 'the session is still on its way')
    check(c.eval(OPEN), 'Global is open before the session', c.eval("el('shutbar').innerText"))

    check(c.wait("!!sess", 20), 'the session came')
    check(c.wait("roomAccess.global.may_write", 10), 'the station says may_write now')
    check(c.eval(OPEN), 'Global is still open, the field enabled', c.eval("el('shutbar').innerText"))
    c.eval("el('txt').value='hello from a newcomer';sendMsg()")
    sent = lambda: json.loads(urllib.request.urlopen(URL + '__sent', timeout=5).read())
    check(c.wait("true") and any('hello from a newcomer' in w for w in sent()), 'and a message goes out')

    c.eval("switchRoom('regional')")
    check(c.eval(SHUT), 'Regional (asked): the bar and a disabled field, together')
    c.eval("switchRoom('global')")
    check(c.eval(OPEN), 'back in Global: open again')
finally:
    if c:
        c.close()
    station.kill()
print('\n%s' % ('ALL PASSED' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
