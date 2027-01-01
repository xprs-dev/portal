#!/usr/bin/env python3
"""A station that speaks just enough of spec/API-HTTP.md for the web chat.

    python3 contract/mock_station.py [port] [archive-delay-seconds]

The delay holds what is sent out of history that long, as a real station's
archive does (it files its writes in batches, every 20 s in core).

Serves dist/chat_page.html at / (gzipped, as both editions do; with
MOCK_PAGE=lite the board page, chat_page.lite.html), the map's libraries at
/lib/<name> (dist/lib, as the server and the app do; not on a board), the
/api/services answer an app host gives (`page.tabs`, `page.app`), a history of
public rows, POST /api/xprs/send, which it records, and files by reference
(GET/POST /api/xprs/file/<ref>, kept in memory). It exists so the page
can be tested without a board and without a phone.
"""
import base64
import gzip
import hashlib
import json
import re
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SENT = []
ASKS = []        # every history ask: its since= and how many rows it got
# `cursor` and `after` (API-HTTP.md): rows are numbered as they are filed, so
# an ask can be answered with only what was filed since the last one.
# MOCK_NO_CURSOR=1 is a station that knows neither.
FILED = {}       # id(row) -> its number
FILED_N = [0]
CURSOR = os.environ.get('MOCK_NO_CURSOR') != '1'
ARCHIVE_DELAY = 0      # seconds a sent row waits before history shows it
FILES = {}             # sha256 hex -> (bytes, content type)
FILE_MAX = 2 * 1024 * 1024
FILE_TYPES = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'gif': 'image/gif',
              'webp': 'image/webp', 'avif': 'image/avif', 'bmp': 'image/bmp', 'txt': 'text/plain',
              'md': 'text/markdown', 'pdf': 'application/pdf'}


def ref_sha(ref):
    """The SHA-256 hex a reference names (XPRS.md 7.7), or None."""
    m = re.fullmatch(r'([A-Za-z0-9_-]{43}|[0-9a-fA-F]{64})\.([a-z0-9]{1,8})', ref or '')
    if not m:
        return None
    h = m.group(1)
    if len(h) == 64:
        return h.lower()
    return base64.urlsafe_b64decode(h + '=').hex()


ROWS = [{
    'ts': int(time.time()) - 60, 'bearer': 'lan', 'rssi': 0, 'from': 'X1ARKL',
    'to': '', 'type': 'message', 'sig': 'verified', 'own': False,
    'wire': 't:message f:X1ARKL ts:2026-10-15_09:00:00 scope:local m:hello from the mock',
}]
SERVICES = {'ok': True, 'station': os.environ.get('MOCK_CALL', 'X3MOCK'), 'features': {}, 'serve': [],
            'page': {'tabs': ['chat', 'traffic', 'alerts'], 'config': False, 'app': '/app',
                     'session': True, 'mailbox': True, 'admin': True, 'moderation': True,
                     'rooms': True, 'alerts': 'moderators'},
            'file': {'get': True, 'put': True, 'max': FILE_MAX}}
# MOCK_LINKCARD: a station with the internet makes link cards (GET
# /api/linkcard), as the server edition and a phone do; the card is fixed,
# its picture a small file the mock holds.
LINKCARD = bool(os.environ.get('MOCK_LINKCARD'))
if LINKCARD:
    SERVICES['page']['linkcard'] = True
# MOCK_TEXT: a station that runs wapps as text (POST /api/text, API-HTTP.md):
# two games that count, kept by the lock of the person.
TEXT = {'open': {}, 'kept': {}, 'screens': 0, 'now': 0, 'most': 0}
if os.environ.get('MOCK_TEXT'):
    SERVICES['page']['text'] = True


def text_games(who, b):
    def page(g):
        n = TEXT['kept'].get((b.get('lock'), g), 0)
        return ('%s: %d\r\n\r\n\x1b[38;5;11m  1. \x1b[0mOne more\r\n\x1b[38;5;11m  0. \x1b[0mLeave the game\r\n\r\n'
                '\r\x1b[1;33mYour choice: \x1b[0m\x1b[K' % (g.title(), n))
    shell = '\r\x1b[1;32m%s\x1b[0m:\x1b[1;34m/games\x1b[0m\x1b[1m$\x1b[0m ' % (who.lower() + '@mock')
    s = TEXT['open'].get(b.get('id'))
    out = ''
    if s is None or s['who'] != who:
        TEXT['screens'] += 1
        TEXT['open'] = {k: v for k, v in TEXT['open'].items() if v['who'] != who}
        s = {'who': who, 'game': ''}
        b['id'] = 's%d' % TEXT['screens']
        TEXT['open'][b['id']] = s
        out = shell + '\x1b[K'
    typed = b.get('in') or ''
    while typed:
        if s['game']:
            k, typed = typed[0], typed[1:]
            if k == '1':
                TEXT['kept'][(b.get('lock'), s['game'])] = TEXT['kept'].get((b.get('lock'), s['game']), 0) + 1
                out += '1\x1b[K\r\n' + page(s['game'])
            elif k in '0\x03':
                s['game'] = ''
                out += k.strip('\x03') + '\r\n' + shell + '\x1b[K'
        else:
            line, _, typed = typed.partition('\r')
            line = line.strip('\x03')
            if not line:
                continue
            out += shell + line + '\x1b[K\r\n'
            if line in ('play count', 'play other'):
                s['game'] = line[5:]
                out += page(s['game'])
            else:
                out += 'There is no game with this name.\r\n' + shell + '\x1b[K'
    r = {'ok': True, 'id': b['id'], 'out': out, 'ended': False}
    if b.get('scenes'):
        r['scene'] = {'key': 'home', 'blocks': [{'k': 'tiles', 'items': [
            {'i': 1, 'id': 'play count', 'title': 'Count', 'sub': 'Counts.', 'color': '#9A3412'},
            {'i': 2, 'id': 'play other', 'title': 'Other', 'sub': 'Counts too.', 'color': '#0F766E'}]}]}
    return r


# MOCK_WIFI: a board, which joins an internet WiFi and lists `settings`.
if os.environ.get('MOCK_WIFI'):
    SERVICES['page']['tabs'] = SERVICES['page']['tabs'] + ['settings']
    SERVICES['page']['gallery'] = True   # a board with a card keeps photographs
    SERVICES['page']['storage'] = True   # and music and files
WIFI_JOINS = []
WIFI = {'ok': True, 'ssid': 'home', 'up': True, 'internet': True, 'join': 'idle',
        'why': '', 'known': [{'ssid': 'home', 'internet': True}]}
# An active alert the station holds (XPRS.md 10.10.2).
ROWS.append({
    'id': '3c7e21', 'ts': int(time.time()) - 30, 'bearer': 'lora', 'rssi': -80,
    'from': 'X3RLY7', 'to': '', 'type': 'warning', 'sig': 'verified', 'own': False,
    'wire': 't:warning f:X3RLY7 kind:outage sev:watch ts:2026-11-06_18:00:00 m:power cut in block C',
})
# A post the station holds (XPRS.md 18), split in two parts (7.6).
for i, part in enumerate(('The wire ends are the whole job.', 'Everything else is decoration.')):
    ROWS.append({
        'id': 'b10%d' % i, 'ts': int(time.time()) - 600, 'bearer': 'lan', 'rssi': 0,
        'from': 'X1QZ3N', 'to': '', 'type': 'blog', 'sig': 'verified', 'own': False,
        'wire': 't:blog f:X1QZ3N ts:2026-08-08_14:26:40 title:antenna-notes tag:radio '
                'n:%d/2 m:%s' % (i + 1, part),
    })
# Rooms the station hosts (10.10.1): call -> meta; the roster is ROOM_ROLES.
ROOMS = {}
ROOM_ROLES = {}   # (call, member) -> 'invited' | 'member' | 'mod'
ROOM_N = [0]


def room_json(call, who, admin):
    m = ROOMS[call]
    role = ROOM_ROLES.get((call, who), 'none')
    members_only = m['visibility'] == 'private' or m['posting'] != 'anyone'
    j = {'call': call, 'name': m['name'], 'about': m.get('about', ''),
         'kind': m.get('kind', 'chat'), 'mesh': m.get('mesh', False), 'shared': m.get('shared', False)}
    if m.get('shared'):
        j['peers'], j['seen'] = m.get('peers', []), m.get('seen', [])
    if m.get('mirrored'):
        j['mirrored'], j['owner'] = True, m['owner']
    if m.get('kind') == 'mesh':
        j['station_role'] = 'owner' if not m.get('mirrored') else ROOM_ROLES.get((call, 'X3MOCK'), 'none')
    j.update({
         'visibility': m['visibility'], 'posting': m['posting'], 'role': role,
         'can_post': bool(who) and (not members_only or role in ('member', 'mod'))})
    if role == 'invited':
        j['offer'] = 'b1b1b1'
    if admin or role == 'mod':
        for r, k in (('member', 'members'), ('mod', 'moderators'), ('invited', 'invited')):
            j[k] = sorted(c for (g, c), v in ROOM_ROLES.items() if g == call and v == r)
    return j
# MOCK_GROUPS: a closed group with folders (XPRS.md 10.2), as a station that
# holds its roster answers it: the group's record carries `subs`, each folder
# a group of its own. Anybody with a session is a member, so the page lets
# them write.
GROUPS = {}
if os.environ.get('MOCK_GROUPS'):
    GROUPS['X5EMB0'] = {'name': 'Embaixada', 'subs': ['X5EMB1', 'X5EMB2']}
    GROUPS['X5EMB1'] = {'name': 'Forum', 'subs': []}
    GROUPS['X5EMB2'] = {'name': 'Eventos', 'subs': []}
    for i, (who, words) in enumerate([('X1RD89', 'Bem-vindos à Embaixada!'),
                                      ('X1QZ3N', 'Olá a todos'),
                                      ('X1RD89', 'As pastas estão em baixo')]):
        ROWS.append({'id': 'e%05x' % i, 'ts': int(time.time()) - 3600 + i * 60, 'bearer': 'lan',
                     'rssi': 0, 'from': who, 'to': 'X5EMB0', 'type': 'message', 'sig': 'verified',
                     'own': False, 'wire': 't:message f:%s d:X5EMB0 ts:2026-12-11_08:%02d:00 m:%s' % (who, i, words)})


def group_record(g, who):
    rec = {'state': 'open', 'verified': True, 'name': GROUPS[g]['name'],
           'n': sum(1 for r in ROWS if r['to'] == g),
           'role': 'member' if who else 'none'}
    if GROUPS[g]['subs']:
        rec['subs'] = [{'g': c, 'name': GROUPS[c]['name'],
                        'n': sum(1 for r in ROWS if r['to'] == c)} for c in GROUPS[g]['subs']]
    return rec


if os.environ.get('MOCK_FORUM'):
    # A forum room (XPRS.md 18.5) with a topic and a comment on it.
    ROOMS['X5F0RM'] = {'name': 'Radio', 'about': 'antennas and such', 'kind': 'forum',
                       'visibility': 'public', 'posting': 'anyone'}
    ROWS.append({'id': '5f2c1a', 'ts': int(time.time()) - 900, 'bearer': 'web', 'rssi': 0,
                 'from': 'X1RD89', 'to': 'X5F0RM', 'type': 'blog', 'sig': 'verified', 'own': False,
                 'wire': 't:blog f:X1RD89 d:X5F0RM ts:2026-08-08_16:02:10 title:balun-question tag:radio '
                         'm:Which balun did the dipole get, and did it matter?'})
    ROWS.append({'id': '9b7e44', 'ts': int(time.time()) - 300, 'bearer': 'web', 'rssi': 0,
                 'from': 'X1QZ3N', 'to': 'X5F0RM', 'type': 'blog', 'sig': 'verified', 'own': False,
                 'wire': 't:blog f:X1QZ3N d:X5F0RM ts:2026-08-08_16:40:00 r:5f2c1a '
                         'm:A 1:1 current balun. It was the wire, not the balun.'})


def may_read_room(room, token):
    """Anyone for a public room; its members and the administrator for a private one."""
    m = ROOMS.get(room)
    if m is None:
        return False
    if m['visibility'] != 'private':
        return True
    who = SESSIONS.get(token)
    return who == ADMIN['call'] or ROOM_ROLES.get((room, who)) in ('member', 'mod')


def forum_topics(room):
    """The index: titled posts, newest edition per author and title, replies counted."""
    posts = [r for r in ROWS if r['to'] == room and r['type'] == 'blog'
             and r.get('id') not in REMOVED and r['from'] not in AWAY]
    topics = {}
    for r in sorted(posts, key=lambda r: r['ts']):
        head = r['wire'].split(' m:')[0] + ' '
        if ' title:' not in head or ' remove:' in head:
            continue
        if ' n:' in head and ' n:1/' not in head:
            continue    # the mock files parts as rows; the first stands for the post
        title = head.split(' title:')[1].split(' ')[0]
        prev = topics.get((r['from'], title))
        topics[(r['from'], title)] = {
            'id': r['id'], 'title': title, 'from': r['from'], 'ts': r['ts'], 'replies': 0,
            'last': r['ts'], 'edited': prev is not None, 'ids': (prev['ids'] if prev else []) + [r['id']]}
    for r in posts:
        head = r['wire'].split(' m:')[0] + ' '
        if ' title:' in head or ' r:' not in head or ' remove:' in head:
            continue
        ref = (head.split(' root:')[1] if ' root:' in head else head.split(' r:')[1]).split(' ')[0]
        for t in topics.values():
            if ref in t['ids']:
                t['replies'] += 1
                t['last'] = max(t['last'], r['ts'])
    out = sorted(topics.values(), key=lambda t: -t['last'])[:100]
    for t in out:
        del t['ids']
    return out


# /api/admin (the rules are WebChatApi's, tested in the core; this answers
# the shapes). MOCK_REMOTE makes every visitor one from the internet.
ADMIN = {'call': None}
# MOCK_PERSON: this station is X1WATT's own X3 (its administrator), keeping
# what a Homepage shows (app/docs/plan-homepage.md): the person's identity,
# their home text with its layout lines, a status and a post.
if os.environ.get('MOCK_PERSON'):
    ADMIN['call'] = 'X1WATT'
    _t = int(time.time())
    for _i, (_type, _wire) in enumerate([
            ('identity', 't:identity f:X1WATT ts:2026-12-11_09:00:00 nick:Brito m:-'),
            ('blog', 't:blog f:X1WATT ts:2026-12-11_09:10:00 title:home '
                     'm:sections: home, blog, status, recommends\u2028recommend: X1ARKL\u2029Radio, maps and *mesh* things.'),
            ('status', 't:status f:X1WATT ts:2026-12-11_09:20:00 m:On the hill with the T-Deck'),
            ('blog', 't:blog f:X1WATT ts:2026-12-11_09:30:00 title:first-light tag:radio m:The antenna works.')]):
        ROWS.append({'id': 'p%05d' % _i, 'ts': _t - 600 + _i * 60, 'bearer': 'web', 'rssi': 0,
                     'from': 'X1WATT', 'to': '', 'type': _type, 'sig': 'verified', 'own': False,
                     'wire': _wire})
    # X1AWAY's devices are off and this station keeps their words (XPRS.md
    # 12.9); X1FAR's are kept elsewhere, named in `try`.
    for _i, (_type, _wire) in enumerate([
            ('identity', 't:identity f:X1AWAY ts:2026-12-11_08:00:00 nick:Away m:-'),
            ('status', 't:status f:X1AWAY ts:2026-12-11_08:10:00 m:Out on the boat')]):
        ROWS.append({'id': 'a%05d' % _i, 'ts': _t - 7200 + _i * 60, 'bearer': 'rns', 'rssi': 0,
                     'from': 'X1AWAY', 'to': '', 'type': _type, 'sig': 'verified', 'own': False,
                     'wire': _wire})
KEEPERS = {'X1FAR': ['X3FAR']} if os.environ.get('MOCK_PERSON') else {}
SETTINGS = {'local_private': True, 'who_may_post': 'everyone', 'who_may_alert': 'moderators',
            'reach_alerts': 'regional', 'reach_posts': 'regional', 'reach_chat': 'global',
            'follow': '', 'peers_mode': 'open', 'peers': '',
            # Where the station is: the app's own choice (XprsSharedPosition),
            # nothing shared until the administrator says (pos_chosen).
            'pos_share': False, 'pos_chosen': False, 'pos_at': '', 'pos_range': 100000}


def place_aired():
    """page.place: what the station airs (XPRS.md 6.2.1), as the core's
    xprsPosAuthored writes it: the digits past the range barred."""
    if not SETTINGS['pos_share'] or ',' not in SETTINGS['pos_at']:
        return None
    m = SETTINGS['pos_range']
    keep = 4 if m <= 10 else 3 if m <= 100 else 2 if m <= 1000 else 1 if m <= 10000 else 0
    def cut(v):
        t = '%.4f' % v
        at = t.index('.') + 1 + keep if keep else t.index('.')
        return t[:at] + '\u2588' * (len(t) - at)
    lat, lon = (float(x) for x in SETTINGS['pos_at'].split(','))
    return {'pos': cut(lat) + ',' + cut(lon), 'acc': m}
LOCAL = not os.environ.get('MOCK_REMOTE')
# MOCK_LOCATE: a board, which can ask its owner's phone in reach where it is
# (XPRS.md 8, q:pos); the phone "answers" three seconds later.
LOCATE = bool(os.environ.get('MOCK_LOCATE'))
ASKED = {'at': 0}


def place_answered():
    if ASKED['at'] and time.time() - ASKED['at'] >= 3:
        ASKED['at'] = 0
        SETTINGS['pos_at'] = '38.70771,-9.13654'


# XPRS.md 10.10, the shapes only (the rules are WebChatApi's): callsign ->
# 'invited' | 'mod'; removed message ids; callsigns sent away.
ROLES, REMOVED, AWAY = {}, [], []
OFFER = 'a0a0a0'


def admin_state(token):
    call = SESSIONS.get(token)
    you = call is not None and call == ADMIN['call']
    st = {'ok': True, 'admin': ADMIN['call'], 'you': you, 'local': LOCAL,
          'claimable': ADMIN['call'] is None and LOCAL,
          'station': 'X3MOCK', 'role': ROLES.get(call, 'none'),
          'public_moderators': [x for x in os.environ.get('MOCK_PUBLIC_MODS', '').split(',') if x]}
    if st['role'] == 'invited':
        st['offer'] = OFFER
    # MOCK_ROOMS: the chat rooms' rules as the server edition says them
    # (X3PTZM): Global open to everyone, Local and Regional by asking. Only
    # a session may_write; a newcomer without one yet is told may_write false.
    if os.environ.get('MOCK_ROOMS'):
        rule = {'local': ('local', 'asked'), 'regional': ('everyone', 'asked'),
                'global': ('everyone', 'everyone')}
        st['rooms'] = {r: {'read': rd, 'write': wr, 'may_read': True,
                           'may_write': call is not None and wr == 'everyone'}
                       for r, (rd, wr) in rule.items()}
    if you:
        place_answered()
        st['settings'] = dict(SETTINGS, pos_locate=LOCATE, pos_asking=ASKED['at'] > 0)
    if you or st['role'] == 'mod':
        st['moderators'] = sorted(c for c, r in ROLES.items() if r == 'mod')
        st['invited'] = sorted(c for c, r in ROLES.items() if r == 'invited')
        st['away'] = [{'call': c} for c in AWAY]
    return st
SESSIONS = {}      # token -> callsign
NONCE = 'c0ffee0123456789'
FILE_ROOM = {}     # file digest -> the hosted room it was posted in
ADDRESSED = []     # rows only a session may read (to be set by /__inject)
KEYS = {}          # callsign -> x-only pubkey bytes, from t:identity k:npub
MAILBOX = {}       # callsign -> hold: list from its verified t:mailbox
SERVED = set()     # visitors this station offered itself to (12.8.3 step zero)

# The page's signature scheme (page/xprs_crypto.js xprsSign): sig = e16 || s32,
# e16 the first sixteen bytes of tagged('XPRS/challenge', rx || px || digest),
# digest = sha256 of the wire without sig:/via:. Verified with the curve of
# test/bip340_ref.py: R = s*G - e*P must give back the same e16.
import importlib.util as _ilu
_ref = None
def _curve():
    global _ref
    if _ref is None:
        spec = _ilu.spec_from_file_location('bip340_ref', os.path.join(os.path.dirname(__file__), '..', 'test', 'bip340_ref.py'))
        _ref = _ilu.module_from_spec(spec); spec.loader.exec_module(_ref)
    return _ref
B85 = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-+=^!/*?&<>()[]%$#@,;_'
def b85dec(t):
    out = b''
    for i in range(0, len(t), 5):
        v = 0
        for c in t[i:i + 5]: v = v * 85 + B85.index(c)
        out += v.to_bytes(4, 'big')
    return out
BC = 'qpzry9x8gf2tvdw0s3jn54khce6mua7l'
def npub_px(npub):
    data = [BC.index(c) for c in npub.split('1', 1)[1][:-6]]
    acc = bits = 0; out = bytearray()
    for v in data:
        acc = (acc << 5) | v; bits += 5
        while bits >= 8:
            bits -= 8; out.append((acc >> bits) & 255)
    return bytes(out)
def tagged(tag, m):
    t = hashlib.sha256(tag.encode()).digest(); return hashlib.sha256(t + t + m).digest()
def xprs_verified(wire, px):
    m = re.search(r' sig:([!-~]{60})', wire)
    if not m: return False
    sig = b85dec(m.group(1))
    canon = re.sub(r' sig:[!-~]{60}', '', wire); canon = re.sub(r' via:[A-Za-z0-9,\-]+', '', canon)
    digest = hashlib.sha256(canon.encode()).digest()
    e16, s = sig[:16], int.from_bytes(sig[16:48], 'big')
    r = _curve()
    e = int.from_bytes(e16, 'big')
    Pt = r.lift(int.from_bytes(px, 'big'))
    R = r.add(r.mul(s), r.mul((r.N - e) % r.N, Pt))
    if R is None: return False
    rx = R[0].to_bytes(32, 'big')
    return tagged('XPRS/challenge', rx + px + digest)[:16] == e16
if os.environ.get('MOCK_FLOOD'):
    # A busy bridged channel: 200 regional messages newer than the local one,
    # so the newest page of everything holds no Local conversation at all.
    for i in range(200):
        ROWS.append({'ts': int(time.time()) - 50 + i // 10, 'bearer': 'lora',
                     'rssi': -90, 'from': 'MT%06X' % i, 'to': '', 'type': 'message',
                     'sig': 'none', 'own': False,
                     'wire': 't:message f:MT%06X ts:2026-10-15_09:01:%02d '
                             'scope:regional m:flood %d' % (i, i % 60, i)})


def room_of(r):
    """The room= filter: an undirected row, by the scope its author wrote."""
    if r['to'] and not r['to'].startswith('#'):
        return None
    head = r['wire'].split(' m:')[0] + ' '
    for room in ('local', 'regional'):
        if ' scope:%s ' % room in head:
            return room
    return 'global'


if os.environ.get('MOCK_BOARD'):
    # What the boards answer today: no `page`, so the page shows everything,
    # and no `station`: the page reads the callsign from /api/status.
    del SERVICES['page']
    del SERVICES['station']


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype='application/json', extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == '/':
            # MOCK_PAGE=lite: a board, which serves the page without the map
            # and nothing beside it.
            page = 'chat_page.lite.html' if os.environ.get('MOCK_PAGE') == 'lite' else 'chat_page.html'
            raw = open(os.path.join(ROOT, 'dist', page), 'rb').read()
            self._send(200, gzip.compress(raw), 'text/html; charset=utf-8',
                       {'Content-Encoding': 'gzip'})
        elif u.path.startswith('/lib/') and os.environ.get('MOCK_PAGE') != 'lite':
            # The map's libraries, as the server and the app serve them.
            name = u.path[len('/lib/'):]
            f = os.path.join(ROOT, 'dist', 'lib', name)
            if '/' in name or not os.path.isfile(f):
                return self._send(404, {'ok': False})
            ctype = 'text/css' if name.endswith('.css') else 'text/javascript'
            self._send(200, gzip.compress(open(f, 'rb').read()), ctype + '; charset=utf-8',
                       {'Content-Encoding': 'gzip', 'Cache-Control': 'public, max-age=86400'})
        elif u.path == '/app':
            self._send(200, b'<html><body>download page</body></html>', 'text/html')
        elif u.path == '/api/services':
            sv = dict(SERVICES)
            if 'page' in sv:   # what the administrator set, as the station reports it
                sv['page'] = dict(sv['page'], alerts=SETTINGS['who_may_alert'],
                                  **{k[5:]: v for k, v in SETTINGS.items() if k.startswith('page_')})
                if place_aired():
                    sv['page']['place'] = place_aired()
            self._send(200, sv)
        elif u.path == '/__text':
            self._send(200, {'screens': TEXT['screens'], 'most': TEXT['most']})
        elif u.path == '/api/session':
            self._send(200, {'ok': True, 'nonce': NONCE})
        elif u.path == '/api/wifi' and os.environ.get('MOCK_WIFI'):
            self._send(200, WIFI)
        elif u.path == '/__offline':     # test hook: the station loses the internet
            WIFI.update(up=False, internet=None)
            self._send(200, WIFI)
        elif u.path == '/api/status':
            self._send(200, {'ok': True, 'callsign': 'X1BOARD', 'board': 'mock',
                             'uptime_s': 60})
        elif u.path == '/api/admin':
            self._send(200, admin_state((parse_qs(u.query).get('session') or [''])[0]))
        elif u.path == '/api/linkcard' and LINKCARD:
            q = parse_qs(u.query)
            if (q.get('session') or [''])[0] not in SESSIONS:
                return self._send(403, {'ok': False, 'error': 'prove your key first'})
            url = (q.get('url') or [''])[0]
            # The picture: a small JPEG the station keeps, by reference.
            pic = b'\xff\xd8\xff\xe0' + b'mock card picture' * 8
            digest = hashlib.sha256(pic).digest()
            ref = base64.urlsafe_b64encode(digest).decode().rstrip('=') + '.jpg'
            FILES[hashlib.sha256(pic).hexdigest()] = (pic, 'image/jpeg')
            self._send(200, {'ok': True, 'url': url, 'title': 'Antenna survives the storm',
                             'summary': 'A dipole on the ridge kept working.', 'site': 'example.com',
                             'line': 'Antenna survives the storm \u2014 A dipole on the ridge kept working.',
                             'file': 'file:' + ref})
        elif u.path == '/api/rooms' and (parse_qs(u.query).get('topics') or [''])[0]:
            room = parse_qs(u.query)['topics'][0]
            if room not in ROOMS:
                return self._send(404, {'ok': False, 'error': 'no such room'})
            if ROOMS[room].get('kind') not in ('forum', 'gallery', 'music', 'library'):
                return self._send(400, {'ok': False, 'error': 'not a forum room'})
            self._send(200, {'ok': True, 'room': room, 'topics': forum_topics(room)})
        elif u.path == '/api/rooms':
            tok = (parse_qs(u.query).get('session') or [''])[0]
            who, admin = SESSIONS.get(tok), SESSIONS.get(tok) == ADMIN['call']
            self._send(200, {'ok': True, 'rooms': [
                room_json(c, who, admin) for c in sorted(ROOMS, key=lambda c: ROOMS[c]['name'])
                if admin or ROOMS[c]['visibility'] == 'public' or (c, who) in ROOM_ROLES]})
        elif u.path == '/api/xprs/mail':
            q = parse_qs(u.query)
            call = (q.get('call') or [''])[0]
            who = SESSIONS.get((q.get('session') or [''])[0])
            if not call:
                return self._send(400, {'ok': False, 'error': 'mail needs call='})
            if not who or (who != call and who != ADMIN['call']):
                return self._send(403, {'ok': False, 'error': 'mail needs a session for that callsign'})
            rows = [r for r in ADDRESSED if r['to'] == call]
            self._send(200, {'ok': True, 'count': len(rows), 'held': len(ROWS) + len(ADDRESSED),
                             'time': 'synced', 'rows': rows})
        elif u.path == '/api/xprs/history':
            q = parse_qs(u.query)
            kinds = (q.get('kind') or [''])[0].split(',')
            pool = [r for r in ROWS if r.get('_at', 0) <= time.time()]
            for r in pool + ADDRESSED:
                if id(r) not in FILED:
                    FILED_N[0] += 1
                    FILED[id(r)] = FILED_N[0]
            mark = FILED_N[0]
            # Mail is its two parties' (XPRS.md 12.7): a session proving one
            # of them, or the administrator's, reads it; nobody else does.
            who = SESSIONS.get((q.get('session') or [''])[0])
            if who:
                pool += [r for r in ADDRESSED
                         if who == ADMIN['call'] or r['to'] == who or r['from'] == who]
            rows = [r for r in pool if not kinds[0] or r['type'] in kinds]
            call = (q.get('call') or [''])[0]
            if call:
                rows = [r for r in rows if r['from'] == call]
            room = (q.get('room') or [''])[0]
            # The Local room is the station's own network's (WebChatApi):
            # a visitor from the internet is told so, with no rows.
            if room == 'local' and not LOCAL and SETTINGS['local_private']:
                return self._send(200, {'ok': True, 'count': 0, 'held': 0, 'rows': [], 'private': True})
            group = None
            if room in GROUPS:
                group = group_record(room, SESSIONS.get((q.get('session') or [''])[0]))
                rows = [r for r in rows if r['to'] == room]
            elif room in ROOMS:
                tok = (q.get('session') or [''])[0]
                who = SESSIONS.get(tok)
                if ROOMS[room]['visibility'] == 'private' and who != ADMIN['call'] \
                        and (room, who) not in ROOM_ROLES:
                    return self._send(404, {'ok': False, 'error': 'no such room'})
                rows = [r for r in rows if r['to'] == room]
            elif room:
                rows = [r for r in rows if room_of(r) == room]
            else:
                # The general listing is the undirected shelf: a hosted room's
                # rows are read by room= only, as the real engine serves them.
                rows = [r for r in rows if not r['to'].startswith('X5')]
            rows = [r for r in rows if r.get('id') not in REMOVED and r['from'] not in AWAY]
            rows.sort(key=lambda r: -r['ts'])
            root = (q.get('root') or [''])[0]
            if root:
                # A thread (XPRS.md 7.4, 18.5): the post and what names it, oldest first.
                def names(r):
                    head = r['wire'].split(' m:')[0] + ' '
                    return r.get('id') == root or (' r:%s ' % root) in head or (' root:%s ' % root) in head
                rows = [r for r in rows if names(r)][::-1]
            # `since` (epoch seconds, API-HTTP.md): only what is as new, by the
            # author's own time; a packet that carries none is not in it.
            since = (q.get('since') or [''])[0]
            if since.isdigit():
                rows = [r for r in rows if r.get('ts', 0) >= int(since)]
            after = (q.get('after') or [''])[0]
            if CURSOR and after.isdigit() and int(after) <= mark:
                rows = [r for r in rows if FILED.get(id(r), 0) > int(after)]
            ASKS.append({'since': since, 'rows': min(len(rows), int((q.get('limit') or ['30'])[0])),
                         'q': u.query})
            # `until` (epoch seconds, API-HTTP.md): the page before it, newest first.
            until = (q.get('until') or [''])[0]
            if until.isdigit():
                rows = sorted([r for r in rows if r.get('ts', 0) <= int(until)], key=lambda r: -r.get('ts', 0))
            rows = rows[:int((q.get('limit') or ['30'])[0])]
            ans = {'ok': True, 'count': len(rows), 'held': len(ROWS),
                   'time': 'synced', 'rows': rows,
                   'moderation': {'removed': REMOVED, 'away': AWAY}}
            if group:
                ans['group'] = group
            if CURSOR:
                ans['cursor'] = str(mark)
            # One callsign asked: the archivers that keep it (API-HTTP.md `try`).
            if call and ',' not in call:
                ans['try'] = KEEPERS.get(call, [])
            self._send(200, ans)
        elif u.path.startswith('/api/xprs/file/'):
            ref = u.path[len('/api/xprs/file/'):]
            sha = ref_sha(ref)
            if not sha:
                return self._send(400, {'ok': False, 'error': 'not a file reference'})
            if sha not in FILES:
                return self._send(404, {'ok': False, 'error': 'not held'})
            # XPRS.md 11.2: a file posted in a hosted room is served to
            # whoever may read that room, decided at each ask.
            room = FILE_ROOM.get(sha)
            if room and not may_read_room(room, (parse_qs(u.query).get('session') or [''])[0]):
                return self._send(403, {'ok': False, 'error': 'not a public file'})
            data, ctype = FILES[sha]
            self._send(200, data, ctype, {'Cache-Control': '%s, max-age=31536000, immutable' % ('private' if room else 'public'),
                                          'ETag': '"%s"' % sha})
        elif u.path == '/__sent':
            self._send(200, SENT)
        elif u.path == '/__asks':
            # What the page asked of the history, for the thrift tests.
            self._send(200, ASKS)
        else:
            self._send(404, {'ok': False, 'error': 'not here'})

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(n)
        path = urlparse(self.path).path
        if path == '/api/wifi' and os.environ.get('MOCK_WIFI'):
            f = parse_qs(raw.decode())
            who = SESSIONS.get((f.get('session') or [''])[0])
            # The station's rule: online, only the administrator moves it.
            if WIFI['up'] and WIFI['internet'] is not False and who != ADMIN['call']:
                return self._send(403, {'ok': False, 'error': 'the station is online: '
                                        'only its administrator changes its network'})
            WIFI_JOINS.append((f.get('ssid') or [''])[0])
            return self._send(200, {'ok': True, 'join': 'joining'})
        if path == '/__row':
            # A packet heard from elsewhere, for the tests: filed as given.
            ROWS.append(json.loads(raw.decode()))
            return self._send(200, {'ok': True})
        if path == '/__asks_clear':
            del ASKS[:]
            return self._send(200, {'ok': True})
        if path == '/__wifi_joins':
            return self._send(200, WIFI_JOINS)
        if path.startswith('/api/xprs/file/'):
            ref = path[len('/api/xprs/file/'):]
            sha = ref_sha(ref)
            if not sha:
                return self._send(400, {'ok': False, 'error': 'not a file reference'})
            q = parse_qs(urlparse(self.path).query)
            room = (q.get('room') or [''])[0].upper()
            if room and (room not in ROOMS or not may_read_room(room, (q.get('session') or [''])[0])):
                return self._send(403, {'ok': False, 'error': 'not a room you read'})
            if len(raw) > FILE_MAX:
                return self._send(413, {'ok': False, 'error': 'larger than this station keeps'})
            if hashlib.sha256(raw).hexdigest() != sha:
                return self._send(400, {'ok': False, 'error': 'the bytes do not match the reference'})
            FILES[sha] = (raw, FILE_TYPES.get(ref.rsplit('.', 1)[1], 'application/octet-stream'))
            if room:
                FILE_ROOM.setdefault(sha, room)
            return self._send(200, {'ok': True, 'ref': ref, 'size': len(raw)})
        body = raw.decode()
        if path == '/api/session':
            # MOCK_SESSION_DELAY: a station slow to hear a new identity (the
            # page retries on 409), so the room rules arrive before the session.
            time.sleep(float(os.environ.get('MOCK_SESSION_DELAY') or 0))
            # The mock does not check the signature: the real host does
            # (WebChatApi, tested in the app). It checks the nonce.
            try:
                wire = json.loads(body)['wire']
            except Exception:
                return self._send(400, {'ok': False, 'error': 'malformed'})
            if ' m:' + NONCE not in wire:
                return self._send(403, {'ok': False, 'error': 'no such challenge'})
            token = 'tok%d' % (len(SESSIONS) + 1)
            call = wire.split(' f:')[1].split(' ')[0]
            SESSIONS[token] = call
            # Whose mailbox this visitor has, and this station's offer to be
            # it when they have none (XPRS.md 12.8.3 step zero, 9.12).
            holders = list(MAILBOX.get(call, []))
            if not holders and call in SERVED: holders = [SERVICES['station']]
            reply = {'ok': True, 'session': token, 'call': call, 'holders': holders,
                     'mail': len([r for r in ADDRESSED if r['to'] == call])}
            if not holders:
                SERVED.add(call); reply['offer'] = SERVICES['station']
            return self._send(200, reply)
        if path == '/api/text' and os.environ.get('MOCK_TEXT'):
            b = json.loads(body or '{}')
            who = SESSIONS.get(b.get('session'))
            if who is None:
                return self._send(403, {'ok': False, 'error': 'prove your key first'})
            if b.get('wapp') != 'games':
                return self._send(404, {'ok': False, 'error': 'this station does not run that as text'})
            TEXT['now'] += 1
            TEXT['most'] = max(TEXT['most'], TEXT['now'])
            time.sleep(0.05)
            r = text_games(who, b)
            TEXT['now'] -= 1
            return self._send(200, r)
        if path == '/api/admin':
            b = json.loads(body or '{}')
            call, act = SESSIONS.get(b.get('session')), b.get('action')
            if call is None:
                return self._send(403, {'ok': False, 'error': 'prove your key first'})
            if act == 'claim':
                if ADMIN['call']:
                    return self._send(409, {'ok': False, 'error': 'taken'})
                if not LOCAL:
                    return self._send(403, {'ok': False, 'error': "claim it from the station's own network"})
                ADMIN['call'] = call
                ROLES[call] = 'invited'
            elif act in ('appoint', 'dismiss', 'lift'):
                if call != ADMIN['call']:
                    return self._send(403, {'ok': False, 'error': 'not the administrator'})
                who = b.get('call', '')
                if act == 'appoint':
                    ROLES[who] = 'invited'
                else:
                    ROLES.pop(who, None) if act == 'dismiss' else None
                    if act == 'lift' and who in AWAY:
                        AWAY.remove(who)
            elif act == 'locate':
                if call != ADMIN['call']:
                    return self._send(403, {'ok': False, 'error': 'not the administrator'})
                if not LOCATE:
                    return self._send(409, {'ok': False, 'error': 'this station cannot ask for its location'})
                ASKED['at'] = time.time()
            elif act in ('set', 'release'):
                if call != ADMIN['call']:
                    return self._send(403, {'ok': False, 'error': 'not the administrator'})
                if act == 'release':
                    ADMIN['call'] = None
                else:
                    for k, v in (b.get('settings') or {}).items():
                        # The same shapes the station checks (API-HTTP.md).
                        if k.startswith('reach_') and v not in ('local', 'regional', 'global'):
                            return self._send(400, {'ok': False, 'error': '%s must be local, regional or global' % k})
                        if k in ('pos', 'acc', 'pos_chosen'):
                            return self._send(400, {'ok': False, 'error': 'unknown setting %s' % k})
                        if k == 'pos_share':
                            if not isinstance(v, bool):
                                return self._send(400, {'ok': False, 'error': 'pos_share must be true or false'})
                            SETTINGS['pos_chosen'] = True
                            # Yes with no point: a board asks its owner's phone.
                            if v and LOCATE and not SETTINGS['pos_at'] and not (b.get('settings') or {}).get('pos_at'):
                                ASKED['at'] = time.time()
                        if k == 'pos_at' and not (v == '' or (isinstance(v, str) and re.match(
                                r'^-?\d{1,3}(\.\d{1,5})?,-?\d{1,3}(\.\d{1,5})?$', v)
                                and abs(float(v.split(',')[0])) <= 90 and abs(float(v.split(',')[1])) <= 180)):
                            return self._send(400, {'ok': False, 'error': 'pos_at is "lat,lon" in degrees, at most 5 decimals'})
                        if k == 'pos_range' and v not in (100000, 10000, 1000, 100, 10):
                            return self._send(400, {'ok': False, 'error': 'pos_range is one of 100000, 10000, 1000, 100, 10 metres'})
                        if k == 'peers_mode' and v not in ('open', 'named'):
                            return self._send(400, {'ok': False, 'error': 'peers_mode must be open or named'})
                        if k in ('peers', 'follow'):
                            calls = [c for c in re.split(r'[\s,]+', str(v).upper()) if c]
                            for c in calls:
                                if not (re.match(r'^X[1-5][A-Z0-9]{2,5}$', c) or (k == 'follow' and re.match(r'^NPUB1[A-Z0-9]{58}$', c))):
                                    return self._send(400, {'ok': False, 'error': '%s: %s is not a callsign' % (k, c)})
                            v = ' '.join(c.lower() if c.startswith('NPUB1') else c for c in calls)
                        if k.startswith('page_') and v == '':
                            SETTINGS.pop(k, None)   # emptied: gone
                        else:
                            SETTINGS[k] = v
            return self._send(200, admin_state(b.get('session')))
        if path == '/api/rooms':
            b = json.loads(body or '{}')
            if SESSIONS.get(b.get('session')) != ADMIN['call']:
                return self._send(403, {'ok': False, 'error': "only the station's administrator manages rooms"})
            act, call = b.get('action'), b.get('call', '')
            if act in ('create', 'mirror') and b.get('kind') == 'mesh' and any(r.get('kind') == 'mesh' for r in ROOMS.values()):
                return self._send(409, {'ok': False, 'error': 'this station is already in a mesh'})
            if act == 'create':
                ROOM_N[0] += 1
                call = 'X5R%03X' % ROOM_N[0]
                vis = b.get('visibility', 'public')
                ROOMS[call] = {'name': b['name'], 'about': b.get('about', ''), 'visibility': vis,
                               'kind': b.get('kind', 'chat'),
                               'posting': 'members' if vis == 'private' else b.get('posting', 'anyone')}
                if b.get('kind') != 'mesh':
                    ROOM_ROLES[(call, ADMIN['call'])] = 'invited'
            elif act == 'accept':
                if ROOM_ROLES.get((call, 'X3MOCK')) != 'invited':
                    return self._send(409, {'ok': False, 'error': 'nothing offered to this station'})
                ROOM_ROLES[(call, 'X3MOCK')] = 'member'
            elif act == 'mirror':
                ROOMS[call] = {'name': b.get('name') or call, 'about': '', 'kind': b.get('kind', 'forum'),
                               'visibility': 'public', 'posting': 'anyone', 'mirrored': True, 'owner': b['owner']}
            elif call not in ROOMS:
                return self._send(404, {'ok': False, 'error': 'no such room'})
            elif act == 'share':
                ROOMS[call]['mesh'] = bool(b.get('mesh'))
                ROOMS[call]['shared'] = bool(b.get('shared')) or bool(b.get('mesh'))
                ROOMS[call]['peers'] = [p.upper() for p in b.get('peers', [])]
            elif act == 'unmirror':
                del ROOMS[call]
            elif act == 'sync':
                pass
            elif act == 'update':
                for k in ('name', 'about', 'visibility', 'posting', 'kind'):
                    if k in b:
                        ROOMS[call][k] = b[k]
                if ROOMS[call]['visibility'] == 'private':
                    ROOMS[call]['posting'] = 'members'
            elif act == 'close':
                del ROOMS[call]
            elif act in ('add', 'appoint', 'remove'):
                m = b.get('member', '')
                if act == 'remove':
                    ROOM_ROLES.pop((call, m), None)
                else:
                    ROOM_ROLES[(call, m)] = 'invited'
            who = SESSIONS.get(b.get('session'))
            return self._send(200, {'ok': True, 'room': call, 'rooms': [
                room_json(c, who, True) for c in ROOMS]})
        if path == '/__admin':
            return self._send(200, {'admin': ADMIN['call'], 'settings': SETTINGS,
                                    'roles': ROLES, 'removed': REMOVED, 'away': AWAY,
                                    'rooms': ROOMS,
                                    'room_roles': {'%s %s' % k: v for k, v in ROOM_ROLES.items()}})
        if path == '/__inject':
            # A row only a session may read: {"wire":..., "from":..., "to":...}
            r = json.loads(body)
            ADDRESSED.append({'ts': int(time.time()), 'bearer': 'lan', 'rssi': 0,
                              'from': r['from'], 'to': r.get('to', ''),
                              'type': r.get('type', 'message'), 'sig': 'verified',
                              'own': False, 'wire': r['wire']})
            return self._send(200, {'ok': True})
        if path == '/__mailbox':
            # A declaration this station learned from another archiver
            # (XPRS.md 12.9.5): {"call": ..., "hold": [...]}.
            r = json.loads(body)
            MAILBOX[r['call'].split('-')[0].upper()] = [c.upper() for c in r['hold']]
            return self._send(200, {'ok': True})
        if path == '/__rows':
            ROWS.extend(json.loads(body))
            return self._send(200, {'ok': True})
        if path == '/__row':
            ROWS.append(json.loads(body))
            return self._send(200, {'ok': True})
        if urlparse(self.path).path == '/api/xprs/send':
            try:
                wire = json.loads(body)['wire']
            except Exception:
                wire = body
            if not wire.startswith('t:') or ' f:' not in wire or len(wire) > 250:
                return self._send(400, {'ok': False, 'error': 'malformed'})
            # A part of a longer message or post (7.6) that is not its last:
            # the station holds it until the set is whole and answers 202.
            pn = re.search(r' n:(\d)/(\d)', ' ' + wire.split(' m:')[0])
            if pn and int(pn.group(1)) < int(pn.group(2)) and wire.split(' ')[0] in ('t:message', 't:blog'):
                send = self._send
                self._send = lambda code, body, *a, **k: send(
                    202 if code == 200 else code,
                    {'ok': True, 'held': int(pn.group(1))} if code == 200 else body, *a, **k)
            if wire.startswith('t:identity '):
                f = wire.split(' f:')[1].split(' ')[0]
                k = re.search(r' k:(npub1[a-z0-9]+)', wire)
                if k: KEYS[f] = npub_px(k.group(1))
            if wire.startswith('t:mailbox ') or wire.startswith('t:receipt '):
                f = wire.split(' f:')[1].split(' ')[0]
                if f not in KEYS:
                    return self._send(409, {'ok': False, 'error': 'identity unknown'})
                if not xprs_verified(wire, KEYS[f]):
                    return self._send(400, {'ok': False, 'error': 'forged'})
                SENT.append(wire)
                if wire.startswith('t:mailbox '):
                    # `archive:`, or `hold:`, its earlier name (XPRS.md 9.12).
                    h = (re.search(r' archive:([A-Za-z0-9,\-]+)', wire)
                         or re.search(r' hold:([A-Za-z0-9,\-]+)', wire))
                    if h: MAILBOX[f] = h.group(1).split(',')
                else:
                    rid = re.search(r' r:([0-9a-f]+)', wire)
                    if rid:
                        ADDRESSED[:] = [r for r in ADDRESSED if r.get('id') != rid.group(1)]
                return self._send(200, {'ok': True, 'id': 'x%05x' % len(SENT), 'wire': wire})
            if wire.startswith('t:moderate ') and ' d:X5' in wire:
                f = wire.split(' f:')[1].split(' ')[0]
                g = wire.split(' d:')[1].split(' ')[0]
                if ' accept:' in wire and ROOM_ROLES.get((g, f)) == 'invited':
                    ROOM_ROLES[(g, f)] = 'mod' if ' accept:mod' in wire else 'member'
                elif ROOM_ROLES.get((g, f)) != 'mod':
                    return self._send(403, {'ok': False, 'error': 'not a moderator here'})
                SENT.append(wire)
                return self._send(200, {'ok': True, 'id': 'abc123', 'wire': wire})
            if wire.startswith('t:blog ') and ' d:' not in wire.split(' m:')[0]:
                # A post to everybody (XPRS.md 18), aired as given: a part
                # (7.6) carries no signature of its own, so none is asked of it.
                f = wire.split(' f:')[1].split(' ')[0]
                part = ' n:' in wire.split(' m:')[0] + ' '
                if not part and ' sig:' not in wire:
                    return self._send(400, {'ok': False, 'error': 'unsigned'})
                SENT.append(wire)
                ROWS.append({'id': 'b%05x' % len(SENT), 'ts': int(time.time()), 'bearer': 'lan',
                             'rssi': 0, 'from': f, 'to': '', 'type': 'blog',
                             'sig': 'unverified' if part else 'verified', 'own': False, 'wire': wire,
                             '_at': time.time() + ARCHIVE_DELAY})
                return self._send(200, {'ok': True, 'id': 'b%05x' % len(SENT), 'wire': wire})
            if wire.startswith('t:warning ') or wire.startswith('t:info '):
                f = wire.split(' f:')[1].split(' ')[0]
                if ' remove:' not in wire and SETTINGS['who_may_alert'] != 'everyone' \
                        and f != ADMIN['call'] and ROLES.get(f) != 'mod':
                    return self._send(403, {'ok': False, 'error': 'on this station only moderators post alerts'})
                SENT.append(wire)
                ROWS.append({'id': 'a%05x' % len(SENT), 'ts': int(time.time()), 'bearer': 'lan',
                             'rssi': 0, 'from': f, 'to': '', 'type': wire[2:wire.index(' ')],
                             'sig': 'verified', 'own': False, 'wire': wire})
                return self._send(200, {'ok': True, 'id': 'a%05x' % len(SENT), 'wire': wire})
            if ' d:X5' in wire:
                f = wire.split(' f:')[1].split(' ')[0]
                g = wire.split(' d:')[1].split(' ')[0]
                if g in GROUPS:
                    SENT.append(wire)
                    ROWS.append({'id': 'g%05x' % len(SENT), 'ts': int(time.time()), 'bearer': 'lan',
                                 'rssi': 0, 'from': f, 'to': g, 'type': wire[2:wire.index(' ')],
                                 'sig': 'verified', 'own': False, 'wire': wire})
                    return self._send(200, {'ok': True, 'id': 'g%05x' % len(SENT), 'wire': wire})
                m = ROOMS.get(g)
                if m is None:
                    return self._send(404, {'ok': False, 'error': 'no such room'})
                typ = wire[2:wire.index(' ')]
                if m.get('kind') in ('gallery', 'music', 'library'):
                    # API-HTTP.md: the room's staff adds events and pictures,
                    # readers like.
                    staff = f == ADMIN['call'] or ROOM_ROLES.get((g, f)) == 'mod'
                    if typ not in ('blog', 'message', 'file', 'reaction'):
                        return self._send(403, {'ok': False, 'error': 'a gallery takes events, pictures and likes'})
                    if typ != 'reaction' and not staff:
                        return self._send(403, {'ok': False, 'error': 'only the moderators add events and pictures here'})
                elif (m['visibility'] == 'private' or m['posting'] != 'anyone') \
                        and ROOM_ROLES.get((g, f)) not in ('member', 'mod'):
                    return self._send(403, {'ok': False, 'error': 'only members post in this room'})
                if typ == 'blog' and m.get('kind') not in ('forum', 'gallery', 'music', 'library'):
                    return self._send(403, {'ok': False, 'error': 'posts go in a forum room'})
                SENT.append(wire)
                for r in re.findall(r'(?<![A-Za-z0-9_.-])file:([A-Za-z0-9_-]+\.[a-z0-9]{1,8})', wire):
                    h = ref_sha(r)
                    if h:
                        FILE_ROOM[h] = g     # the newest post wins (11.2)
                # The mock files a part as a row like any other (the real engine
                # holds a split post until its last part verifies, 9.1.1).
                ROWS.append({'id': 'r%05x' % len(SENT), 'ts': int(time.time()), 'bearer': 'web',
                             'rssi': 0, 'from': f, 'to': g, 'type': typ,
                             'sig': 'verified', 'own': False, 'wire': wire})
                return self._send(200, {'ok': True, 'id': 'r%05x' % len(SENT), 'wire': wire})
            if wire.startswith('t:moderate '):
                f = wire.split(' f:')[1].split(' ')[0]
                if ' accept:mod' in wire and ROLES.get(f) == 'invited':
                    ROLES[f] = 'mod'
                elif ROLES.get(f) != 'mod':
                    return self._send(403, {'ok': False, 'error': 'not a moderator here'})
                elif ' remove:message' in wire:
                    REMOVED.append(wire.split(' r:')[1].split(' ')[0])
                elif ' revoke:' in wire:
                    AWAY.append(wire.split(' revoke:')[1].split(' ')[0])
            SENT.append(wire)
            if wire.startswith('t:reaction ') and ' d:' not in wire:
                # A like of something said to everybody (XPRS.md 7.5): filed
                # as heard, so the next reader counts it.
                f = wire.split(' f:')[1].split(' ')[0]
                ROWS.append({'id': 'l%05x' % len(SENT), 'ts': int(time.time()), 'bearer': 'web',
                             'rssi': 0, 'from': f, 'to': '', 'type': 'reaction',
                             'sig': 'verified', 'own': False, 'wire': wire})
                return self._send(200, {'ok': True, 'id': 'l%05x' % len(SENT), 'wire': wire})
            # A message to one callsign is mail (XPRS.md 12.1): held for its
            # two parties, read only through a session proving one of them.
            head = wire.split(' m:')[0]
            if wire.startswith('t:message ') and ' d:' in head and ' d:#' not in head:
                f = wire.split(' f:')[1].split(' ')[0]
                d = wire.split(' d:')[1].split(' ')[0]
                ADDRESSED.append({'id': 'm%05x' % len(SENT), 'ts': int(time.time()), 'bearer': 'lan',
                                  'rssi': 0, 'from': f, 'to': d, 'type': 'message',
                                  'sig': 'verified', 'own': False, 'wire': wire})
                return self._send(200, {'ok': True, 'id': 'm%05x' % len(SENT), 'wire': wire})
            return self._send(200, {'ok': True, 'id': 'abc123', 'wire': wire})
        self._send(404, {'ok': False, 'error': 'not here'})


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8780
    ARCHIVE_DELAY = float(sys.argv[2]) if len(sys.argv) > 2 else 0
    ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
