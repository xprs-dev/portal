#!/usr/bin/env python3
"""Build the web chat page for every edition from page/.

    python3 tool/build.py                 # dist/: both pages, .gz, lib/
    python3 tool/build.py --c OUT.c       # also the C array the firmware embeds

Two pages from the one source:

  chat_page.html       the full page, with the map. Its libraries (Leaflet,
                       pmtiles, protomaps-leaflet) are never fetched from the
                       internet: the station that serves the page serves them
                       too, at /lib/<name>, from dist/lib/ (pinned copies in
                       page/lib/, each checked against page/lib/lib.json).
  chat_page.lite.html  the board page: the parts between /*MAP{*/ and
                       /*}MAP*/ cut out and NOMAP set, so the Map view is the
                       list of stations and the page needs no file beside it.
                       --c embeds this one (boards hold no map to draw).

page/chat_page.html carries four markers: /*FONTFACE*/ (replaced by
page/logo-font.css), /*CRYPTO*/ (replaced by page/xprs_crypto.js with its node
test block stripped), /*SEAL*/ (page/xprs_seal.js, which builds on it) and
/*NOSTR*/ (page/xprs_nostr.js, which uses a NOSTR extension as the signer) and
/*MD*/ (page/xprs_md.js, the formatted text of XPRS.md 4.11) and /*PACKET*/
(page/xprs_packet.js, the page's one packet codec, XPRS.md 4) and /*FACES*/
(page/xprs_faces.js, the app's drawn pictures) and /*TERM*/ (page/xprs_term.js,
the screen of the text games, full page only). The result is one self-contained HTML file, which
the firmware stores gzipped and the app serves gzipped (Content-Encoding:
gzip); mtime is 0 so an unchanged page builds to identical bytes.
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_MARK = '// ---- node test against the spec 9.1.2 worked example ----'


def read(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        return f.read()


MAP_PART = re.compile(r'/\*MAP\{\*/\n.*?/\*\}MAP\*/\n', re.S)
NOMAP_OFF = 'var NOMAP=false;'


def lite_of(html):
    """The board page: every map part cut, NOMAP on."""
    out = MAP_PART.sub('', html)
    if '/*MAP{*/' in out or '/*}MAP*/' in out:
        raise SystemExit('build: an unpaired /*MAP{*/ marker in page/chat_page.html')
    if out.count(NOMAP_OFF) != 1:
        raise SystemExit('build: page/chat_page.html must say %r once' % NOMAP_OFF)
    return out.replace(NOMAP_OFF, 'var NOMAP=true;')


def full_of(html):
    """The full page: the markers only taken away."""
    return html.replace('/*MAP{*/\n', '').replace('/*}MAP*/\n', '')


def libs():
    """page/lib/'s files as {name: bytes}, each the one lib.json pins."""
    pins = json.loads(read('page/lib/lib.json'))
    out = {}
    for name, want in sorted(pins['files'].items()):
        with open(os.path.join(ROOT, 'page', 'lib', name), 'rb') as f:
            b = f.read()
        got = hashlib.sha256(b).hexdigest()
        if got != want:
            raise SystemExit('build: page/lib/%s is %s, lib.json pins %s' % (name, got, want))
        out[name] = b
    return out


def build(lite=False):
    html = read('page/chat_page.html')
    js = read('page/xprs_crypto.js')
    if TEST_MARK in js:
        js = js[:js.index(TEST_MARK)]
    html = html.replace('/*FONTFACE*/', read('page/logo-font.css').rstrip('\n'))
    html = html.replace('/*CRYPTO*/', js)
    html = html.replace('/*PACKET*/', read('page/xprs_packet.js'))
    html = html.replace('/*FACES*/', read('page/xprs_faces.js'))
    html = html.replace('/*SEAL*/', read('page/xprs_seal.js'))
    html = html.replace('/*NOSTR*/', read('page/xprs_nostr.js'))
    html = html.replace('/*MD*/', read('page/xprs_md.js'))
    html = html.replace('/*TERM*/', read('page/xprs_term.js').rstrip('\n'))
    html = html.replace('/*TG*/', read('page/xprs_tg.js').rstrip('\n'))
    html = lite_of(html) if lite else full_of(html)
    return html.encode('utf-8')


def c_bytes(b):
    return '\n'.join('    ' + ' '.join('0x%02x,' % c for c in b[i:i + 16])
                     for i in range(0, len(b), 16))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--c', metavar='FILE', help='also write the C array')
    ap.add_argument('--out', default=os.path.join(ROOT, 'dist'))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, page in (('chat_page', build()), ('chat_page.lite', build(lite=True))):
        z = gzip.compress(page, compresslevel=9, mtime=0)
        with open(os.path.join(a.out, name + '.html'), 'wb') as f:
            f.write(page)
        with open(os.path.join(a.out, name + '.html.gz'), 'wb') as f:
            f.write(z)
        print('%s: %d bytes -> %d gzipped' % (name, len(page), len(z)))
    lib = os.path.join(a.out, 'lib')
    shutil.rmtree(lib, ignore_errors=True)
    os.makedirs(lib)
    for name, b in libs().items():
        with open(os.path.join(lib, name), 'wb') as f:
            f.write(b)
    shutil.copy(os.path.join(ROOT, 'page', 'lib', 'lib.json'), lib)
    raw = build(lite=True)
    gz = gzip.compress(raw, compresslevel=9, mtime=0)
    if a.c:
        with open(a.c, 'w') as f:
            f.write('/* GENERATED from portal/page by portal/tool/build.py '
                    '-- edit those, not this.\n *\n'
                    ' * The board page (chat_page.lite: no map, nothing beside it).\n'
                    ' * Stored gzipped and served with Content-Encoding: gzip.\n'
                    ' * %d bytes of page -> %d bytes of flash. */\n'
                    % (len(raw), len(gz)))
            f.write('#include <stddef.h>\n\n')
            f.write('const unsigned char XPRS_CHAT_PAGE_GZ[] = {\n')
            f.write(c_bytes(gz))
            f.write('\n};\n\nconst size_t XPRS_CHAT_PAGE_GZ_LEN = '
                    'sizeof(XPRS_CHAT_PAGE_GZ);\n')


if __name__ == '__main__':
    main()
