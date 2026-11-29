#!/usr/bin/env python3
"""The page works with no internet: nothing it loads comes from elsewhere.

    python3 test/offline_test.py

Builds both pages (tool/build.py) and fails when:
  - either page loads a script, a stylesheet, a font or an image from another
    origin (a link a person taps, <a href>, is not a load and is allowed);
  - the board page (chat_page.lite) still holds any part of the map, or is
    larger than BOARD_BUDGET gzipped;
  - a pinned library in page/lib/ is not the one lib.json names;
  - the script of either page does not parse (node --check).
"""
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
import build  # noqa: E402

# What a board's flash gives the page (C3: 440 KB free, T-Deck: 73 KB, with
# the page counted in), gzipped. Raise it knowingly, never to make a test pass.
BOARD_BUDGET = 130 * 1024

fails = 0


def check(ok, what):
    global fails
    print(('  [PASS] ' if ok else '  [FAIL] ') + what)
    if not ok:
        fails += 1


OUTSIDE = [
    # an element whose address is set in script: s.src='https://...'
    (r'''\.(src|href)\s*=\s*['"](https?:)?//''', 'a script, stylesheet or image from elsewhere'),
    (r'''<(script|link|img|iframe|source|video|audio)\b[^>]*\b(src|href)\s*=\s*['"]?(https?:)?//''',
     'a tag that loads from elsewhere'),
    (r'''url\(\s*['"]?(https?:)?//''', 'a CSS url() from elsewhere'),
    (r'''['"](https?:)?//[^'"\s]+\.(m?js|css|woff2?|ttf|otf)(\?[^'"]*)?['"]''', 'a script, style or font address elsewhere'),
    (r'''@import''', 'a CSS @import'),
    (r'''importScripts\(|new\s+Worker\(\s*['"]https?:''', 'a worker from elsewhere'),
    (r'''//[^'"\s]*(cdnjs|jsdelivr|unpkg|googleapis|gstatic|cloudflare\.com)''', 'a CDN named'),
    (r'''tile\.openstreetmap|\{s\}\.tile|tiles?\.[a-z]+\.(com|org)''', 'a third-party tile server'),
]


def outside(text):
    hits = []
    for rx, what in OUTSIDE:
        for m in re.finditer(rx, text, re.I):
            line = text.count('\n', 0, m.start()) + 1
            hits.append('%s at line %d: %s' % (what, line, text[m.start():m.start() + 70].replace('\n', ' ')))
    return hits


def scripts(html):
    return '\n;\n'.join(m.group(1) for m in re.finditer(r'<script[^>]*>(.*?)</script>', html, re.S))


def parses(js, name):
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(js)
        p = f.name
    try:
        r = subprocess.run(['node', '--check', p], capture_output=True, text=True)
    finally:
        os.unlink(p)
    check(r.returncode == 0, name + ' script parses' + ('' if r.returncode == 0 else ': ' + r.stderr[:300]))


full = build.build().decode('utf-8')
lite = build.build(lite=True).decode('utf-8')

print('full page')
h = outside(full)
check(not h, 'loads nothing from another origin' + ''.join('\n      ' + x for x in h))
check("LIB=(window.XPRS_REMOTE&&window.XPRS_REMOTE.lib)||'/lib/'" in full,
      'its map libraries come from the station (/lib/)')
check('var NOMAP=false;' in full and '/*MAP{' not in full, 'has the map, markers taken away')
parses(scripts(full), 'full page')

print('board page (lite)')
h = outside(lite)
check(not h, 'loads nothing from another origin' + ''.join('\n      ' + x for x in h))
check('var NOMAP=true;' in lite, 'NOMAP is on')
for gone in ('/*MAP{', '/*}MAP', 'function mapInit', 'function mapBase(', 'function mapuiOn',
             'function mapPlace', 'L.map(', 'leaflet.min', 'pmtiles.js', 'protomapsL', "'/lib/'"):
    check(gone not in lite, 'has no %s' % gone)
for kept in ('function mapList', 'function mapChips', 'function mapMatch', 'function mapStations',
             'function loadMap', 'function mapFar'):
    check(kept in lite, 'keeps %s (the list of stations)' % kept)
z = len(gzip.compress(lite.encode('utf-8'), 9, mtime=0))
check(z <= BOARD_BUDGET, 'is %d bytes gzipped, within the board budget of %d' % (z, BOARD_BUDGET))
parses(scripts(lite), 'board page')

print('pinned libraries')
pins = json.load(open(os.path.join(ROOT, 'page', 'lib', 'lib.json')))['files']
for name, want in sorted(pins.items()):
    b = open(os.path.join(ROOT, 'page', 'lib', name), 'rb').read()
    check(hashlib.sha256(b).hexdigest() == want, '%s is the pinned one' % name)
    h = [x for x in outside(b.decode('utf-8', 'replace')) if 'CDN named' not in x]
    check(not h, '%s loads nothing from elsewhere' % name + ''.join('\n      ' + x for x in h))
for name in ('leaflet.min.css', 'leaflet.min.js', 'pmtiles.js', 'protomaps-leaflet.js'):
    check(name in pins, 'the page\'s %s is pinned' % name)

print('\n%s' % ('ALL PASS' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
