#!/usr/bin/env python3
"""The Games tab of a station that runs text games (POST /api/text).

    python3 tool/build.py && python3 test/games_smoke.py

A newcomer, a direct link, a reload and a changed identity, on the mock
station's small game: the calls go one at a time, keys reach the game, what a
game keeps stays with the key, and a station without games has no tab.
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
PROF = os.path.expanduser('~/snap/chromium/common/webchat-games-prof' if BROWSER == 'chromium'
                          else '~/.cache/webchat-games-prof')
PORT = 8797
URL = 'http://127.0.0.1:%d/' % PORT
fails = 0


def check(ok, what, extra=None):
    global fails
    print(('  [PASS] ' if ok else '  [FAIL] ') + what + (('  -- ' + str(extra)) if (extra and not ok) else ''))
    fails += 0 if ok else 1


def _die_with_parent():
    import ctypes
    import signal
    ctypes.CDLL('libc.so.6').prctl(1, signal.SIGKILL)


def station(**env):
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, 'contract', 'mock_station.py'), str(PORT)],
                         env=dict(os.environ, **env), preexec_fn=_die_with_parent)
    time.sleep(1)
    return p


TEXT = "el('gm-screen')?el('gm-screen').innerText:''"
READY = "gm.seen&&!gm.busy"
shutil.rmtree(PROF, ignore_errors=True)
st = station(MOCK_TEXT='1', MOCK_SESSION_DELAY='1')
c = None
try:
    c = Cdp(BROWSER, PROF)
    c.attach()
    c.classic()
    c.load(URL)
    check(c.wait("el('gamesbtn').style.display!=='none'", 10), 'Games is in the menu')
    c.eval("openView('games')")
    check(c.wait("/1\\. Count[^]*2\\. Other/.test(%s)" % TEXT, 20), 'the games are a menu of text', c.eval(TEXT))
    check(c.eval("document.querySelectorAll('#v-games button,#v-games form,#v-games svg').length") == 0, 'with no buttons')
    c.key('1')
    check(c.wait(READY + '&&!!gm.game', 20) and 'Count: 0' in c.eval(TEXT), 'a game opens', c.eval(TEXT))
    check('games$' not in c.eval(TEXT), 'without the prompt of its folder')
    check(c.eval("document.querySelectorAll('#gm-screen [data-key]').length") == 2, 'its choices can be tapped')
    time.sleep(0.3)
    c.key('1')
    check(c.wait("/Count: 1/.test(%s)" % TEXT, 8), 'a typed key is the choice', c.eval(TEXT))
    c.eval("document.querySelector('#gm-screen .cur').parentNode.click()")
    check(c.eval("document.activeElement.id") == 'gm-in', 'a tap on the screen calls the keyboard of a phone')
    c.send('Input.insertText', {'text': '1'})
    check(c.wait("/Count: 2/.test(%s)" % TEXT, 8), 'which types into the game', c.eval(TEXT))
    c.eval("gmOpen('other')")
    check(c.wait("/Other: 0/.test(%s)" % TEXT, 10), 'another game on the same screen', c.eval(TEXT))
    asks = json.loads(urllib.request.urlopen(URL + '__text', timeout=5).read())
    check(asks['screens'] == 2 and asks['most'] == 1, 'one screen for the list, one for the games, one call at a time', asks)
    me = c.eval('mycall')
    c.load('about:blank', ready='true')
    c.load(URL + '#game=count')
    check(c.wait("/Count: 2/.test(%s)" % TEXT, 20) and c.eval('mycall') == me, 'the link opens it where it was left', c.eval(TEXT))
    time.sleep(0.3)
    c.key('0')
    check(c.wait("!gm.game&&/saved/.test(%s)" % TEXT, 8), 'left with 0: the list')
    c.eval("accNew();el('v-games')&&openView('games');gmOpen('count')")
    check(c.wait("gm.who!=='%s'&&/Count: 0/.test(%s)" % (me, TEXT), 20), 'another identity is another player', c.eval(TEXT))
    st.kill()
    st.wait()
    # xprs.chat: the page reaches more stations, and is on the hub itself. Its
    # own station is not asked as another one (that never answers).
    st = station(MOCK_TEXT='1', MOCK_SESSION_DELAY='1', MOCK_CALL='X3N5K5')
    c.load('about:blank', ready='true')
    hook = c.send('Page.addScriptToEvaluateOnNewDocument', {'source':
                  'window.ASKED=[];window.XPRS_REMOTE={archivers:function(){return [];},use:function(){return Promise.reject();},'
                  'ask:function(c,m,p){ASKED.push(c+" "+p);return new Promise(function(){});}}'})
    c.load(URL + '#game=count')
    check(c.wait("/Count: 0/.test(%s)" % TEXT, 20), 'by its link where the page reaches many stations', c.eval(TEXT))
    check(not c.eval("ASKED.filter(function(x){return /N5K5/.test(x)}).length"), 'the hub it is on is asked directly')
    c.send('Page.removeScriptToEvaluateOnNewDocument', {'identifier': hook['identifier']})
    st.kill()
    st.wait()
    st = station()
    c.load('about:blank', ready='true')
    c.load(URL)
    time.sleep(1)
    check(c.eval("el('gamesbtn').style.display") == 'none', 'a station without games shows no tab')
finally:
    if c:
        c.close()
    st.kill()
print('%d failed' % fails if fails else 'ok')
sys.exit(1 if fails else 0)
